"""Run every Streamlit page headlessly and fail on any uncaught exception.

Streamlit renders errors inside the page rather than crashing the process, so a
200 from the server proves nothing. AppTest actually executes each script and
exposes whatever blew up.

    python scripts/app_test.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest                      # noqa: E402

from src.profile import StudentInput                          # noqa: E402

PAGES = [
    ROOT / "app" / "Home.py",
    ROOT / "app" / "pages" / "1_Study_Plan.py",
    ROOT / "app" / "pages" / "2_Progress_Analyzer.py",
    ROOT / "app" / "pages" / "3_Model_Report.py",
]


def main() -> None:
    failures = []
    for page in PAGES:
        at = AppTest.from_file(str(page), default_timeout=240)
        # pages after the intake form expect a saved profile
        at.session_state["profile"] = StudentInput().to_dict()
        at.run()
        if at.exception:
            msgs = [f"{e.type}: {e.message}" for e in at.exception]
            failures.append((page.name, msgs))
            print(f"  FAIL {page.name}")
            for m in msgs:
                print(f"        {m}")
        else:
            widgets = (len(at.selectbox) + len(at.slider) + len(at.multiselect)
                       + len(at.tabs) + len(at.dataframe))
            print(f"  ok   {page.name:<28} "
                  f"{len(at.markdown)} markdown, {widgets} widgets, "
                  f"{len(at.error)} errors, {len(at.warning)} warnings")

    # the intake form is the whole point of the app, so exercise it for real
    print()
    print("interaction")
    at = AppTest.from_file(str(PAGES[0]), default_timeout=300)
    at.run()
    for widget in at.number_input:
        widget.set_value(55.0)
    submit = [b for b in at.button if "Generate" in b.label]
    if not submit:
        failures.append(("intake form", ["no submit button found"]))
        print("  FAIL intake form: no submit button")
    else:
        submit[0].click().run()
        if at.exception:
            msgs = [f"{e.type}: {e.message}" for e in at.exception]
            failures.append(("intake form", msgs))
            print(f"  FAIL intake form: {msgs}")
        elif "profile" not in at.session_state:
            failures.append(("intake form", ["profile was not saved"]))
            print("  FAIL intake form: profile was not saved")
        else:
            marks = at.session_state["profile"]["subject_marks"]
            tiles = sum(str(m.value).count("class='cell'") for m in at.markdown
                        if "class='ledger'" in str(m.value))
            print(f"  ok   submitted marks {sorted(set(marks.values()))}, "
                  f"assessment rendered {tiles} stat tiles")

    # regression: fixed widget keys used to make the sample buttons do nothing,
    # because Streamlit restores a widget's value from its key on every rerun
    at = AppTest.from_file(str(PAGES[0]), default_timeout=300)
    at.run()
    before = [n.value for n in at.number_input]
    sample = [b for b in at.button if b.label == "High performer"]
    if not sample:
        failures.append(("sample button", ["button not found"]))
        print("  FAIL sample button: not found")
    else:
        sample[0].click().run()
        after = [n.value for n in at.number_input]
        if before == after:
            failures.append(("sample button", ["form did not reload with new values"]))
            print("  FAIL sample button: form kept its old values")
        else:
            print(f"  ok   sample button reloaded the form "
                  f"({before[0]:.0f} -> {after[0]:.0f})")

    print()
    if failures:
        print(f"{len(failures)} page(s) failed")
        sys.exit(1)
    print("all pages rendered without exceptions")


if __name__ == "__main__":
    main()
