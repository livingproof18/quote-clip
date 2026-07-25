import argparse
import sys

from app.runtime_checks import (
    assert_application_temp_clean,
    is_ready,
    run_runtime_checks,
    runtime_report_lines,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Check backend runtime dependencies.")
    parser.add_argument("--assert-temp-clean", action="store_true")
    args = parser.parse_args()

    results = run_runtime_checks()
    for line in runtime_report_lines(results):
        print(line)

    ready = is_ready(results)
    if args.assert_temp_clean:
        clean = assert_application_temp_clean()
        print(f"application temporary directories: {'clean' if clean else 'leftovers found'}")
        ready = ready and clean

    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
