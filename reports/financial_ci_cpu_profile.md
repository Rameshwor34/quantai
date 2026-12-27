# Linux CPU CI dependency constraint profile

Audit Q295/Q296. Exact observed install versions from successful PR #6
[CI run 52114465643](https://github.com/Rameshwor34/quantai/actions/runs/52114465643)
on Linux Python 3.12.16. The two successful pip installation summaries
listed 92 runtime/development packages (excluding the local project);
the environment also reported pip 26.3.1. Captured CPU torch is
2.16.0+cpu. The separate universal requirements.lock remains unchanged;
it includes platform/GPU-specific dependencies and is not a CI CPU lock.

The new constraint file pins these observed versions for CI dependency
resolution and the workflow selects exact pip and CPU torch versions.
The base OS image, build isolation, native libraries and artifact hashes
are not completely locked by this change. New dependencies still require
review; the constraints are not proof of a complete installed inventory
on another platform or a security certificate. The advisory status of
Pillow and LightGBM must still be assessed independently. The new
workflow must pass on this exact commit before claiming this profile
was reproduced. No local dependency reinstall or extra test batch was
launched.

Six action repositories are pinned at full commit SHA in CI, five from
the actual GitHub runner downloads in the successful CI or secret-scan
logs and one from the official AWS action annotated v4 tag's peeled
commit. The AWS deployment condition and permissions remain unchanged;
that action was not executed and no cloud deployment is authorized.
Immutable reference syntax is not publisher/security certification.
