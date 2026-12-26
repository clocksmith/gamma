"""Install research hooks in an extracted DopplerX 0.2.10 package."""

import hashlib
import json
import shutil
from pathlib import Path


def replace(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise ValueError(f"Expected exactly one hook site in {path}")
    path.write_text(source.replace(old, new))


root = Path("node_modules/dopplerx")
archive = Path("deploy/artifacts/dopplerx-0.2.10.tgz")
with archive.open("rb") as file:
    assert hashlib.file_digest(file, "sha512").hexdigest() == (
        "9af9dc5017fefbd281f1757ed4547721bebddb6af95b83bd2d1d85928d60190317"
        "e711223f6b82c97aeef6cef06cb43974b2e8ba590712f9c05a0ede6bae9689"
    )
assert json.loads((root / "package.json").read_text())["version"] == "0.2.10"
hooks = root / "src/research/inkling-self-edit.mjs"
if hooks.exists():
    raise FileExistsError(hooks)
hooks.parent.mkdir(exist_ok=True)
shutil.copyfile("runtime-hooks.mjs", hooks)
loader = root / "src/loader/inkling2-loop-loader.js"
replace(
    loader,
    "import { getDevice } from '../gpu/device.js';",
    "import { getDevice } from '../gpu/device.js';\n"
    "import { captureMessageProjection } from '../research/inkling-self-edit.mjs';",
)
replace(
    loader,
    "    return requireWeight2D(val, loc.shape, name);",
    "    const weight = requireWeight2D(val, loc.shape, name);\n"
    "    captureMessageProjection(name, weight, getDevice());\n"
    "    return weight;",
)
executor = root / "src/inference/pipelines/text/execution/schedule-executor.js"
replace(
    executor,
    "import { getDevice } from '../../../../gpu/device.js';",
    "import { getDevice } from '../../../../gpu/device.js';\n"
    "import { incomingMessage, traceSchedule } from '../../../../research/inkling-self-edit.mjs';",
)
replace(
    executor,
    "  const schedule = resolvePipelineExecutionSchedule(config);",
    "  const schedule = resolvePipelineExecutionSchedule(config);\n"
    "  traceSchedule(schedule.steps);",
)
replace(
    executor,
    "          messagesBuf,\n          numTokens,",
    "          messagesBuf ? incomingMessage(messagesBuf, getDevice()) : null,\n"
    "          numTokens,",
)
