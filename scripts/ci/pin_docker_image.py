"""Record the actual RepoDigest of the official image explicitly pulled by CI.

This helper never pulls an image. The workflow's preceding docker pull is the
only network image acquisition; product execution receives an existing digest.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess


IMAGE = "python:3.12-slim"
OFFICIAL_DIGEST = re.compile(r"(?:(?:docker\.io/)?library/)?python@sha256:[0-9a-f]{64}\Z")


def inspect(image: str) -> dict:
    result = subprocess.run(["docker", "image", "inspect", image], capture_output=True,
                            text=True, encoding="utf-8", check=True, timeout=30)
    records = json.loads(result.stdout)
    if not isinstance(records, list) or len(records) != 1:
        raise RuntimeError("Docker did not return one local image record.")
    return records[0]


def main() -> None:
    tagged = inspect(IMAGE)
    digests = sorted(value for value in tagged.get("RepoDigests", [])
                     if isinstance(value, str) and OFFICIAL_DIGEST.fullmatch(value))
    if not digests:
        raise RuntimeError("The explicitly pulled official image has no verified repository digest.")
    pinned = digests[0]
    resolved = inspect(pinned)
    image_id = tagged.get("Id")
    if not isinstance(image_id, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id):
        raise RuntimeError("The local image identifier is invalid.")
    if resolved.get("Id") != image_id:
        raise RuntimeError("The digest does not resolve to the explicitly pulled local image.")
    environment_file = os.environ.get("GITHUB_ENV")
    if environment_file:
        with Path(environment_file).open("a", encoding="utf-8") as handle:
            handle.write(f"TECH_REVIEW_DOCKER_IMAGE={pinned}\n")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as handle:
            handle.write("## Real Docker integration fixture\n\n")
            handle.write(f"Explicit CI pull: `{IMAGE}`\n\nResolved local digest: `{pinned}`\n\n")
            handle.write(f"Local image ID: `{image_id}`\n\n")
            handle.write("The following tests check execution, threshold outcomes and cleanup with synthetic inputs. "
                         "They are not a scientific product benchmark. The product does not pull images.\n")
    print(json.dumps({"requested_image": IMAGE, "pinned_image": pinned, "local_image_id": image_id}))


if __name__ == "__main__":
    main()
