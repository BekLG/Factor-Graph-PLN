# MeTTa test-driven development

For every new project-owned `.metta` file, including examples, write automated test cases first. For a bug fix, start with a regression case that reproduces the defect.

1. When the local `TODO.md` is present, add a checkbox under Tests naming the file and the behavior to verify. Keep that checklist Git-ignored.
2. Add the cases to the standard test suite under `tests/`. Exercise the actual MeTTa on PeTTa. Include a known result and meaningful boundary or failure cases. For examples, run the example file itself and assert its observable results.
3. Run the new cases and verify they fail for the intended reason. Implement the smallest change that passes, then refactor and rerun the tests.
4. Run `python3 run.py check` and the relevant integration suites. Preserve native truth values and evidence stamps. Use independent expected values for numerical checks.
5. Tick each local test item as soon as its checks pass. Include the tests with the implementation when committing.
