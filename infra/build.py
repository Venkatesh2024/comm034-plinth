"""Assemble a minimal build context. Do not upload a working directory."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def context(path, files):
    for name in files:
        src = (ROOT/name).resolve(strict=True)
        if not src.is_relative_to(ROOT) or src.is_symlink() or not src.is_file():
            raise ValueError("Unexpected build source")
        dst = path/src.relative_to(ROOT)
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dst)


def main():
    env = os.environ
    project = env["GOOGLE_TARGET"]
    tool = shutil.which("gcloud")
    if not tool:
        raise RuntimeError("Install the Google Cloud CLI.")
    live = subprocess.check_output(
        [tool,"config","get-value","project","--quiet"],text=True).strip()
    if live != project:
        raise RuntimeError("Select the dedicated project in your private CLI profile first.")
    image = env["IMAGE_NAME"]
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        context(path,json.loads(env["BUNDLE_FILES"]))
        config = path/"cloudbuild.json"
        config.write_text(json.dumps({
            "steps":[{"name":"gcr.io/cloud-builders/docker",
                      "args":["build","-t",image,"."]}],
            "images":[image],
            "options":{"logging":"CLOUD_LOGGING_ONLY"}
        }),encoding="utf8")
        subprocess.run([
            tool,"builds","submit",str(path),"--config",str(config),
            "--service-account",env["BUILD_SA"],"--region",env["BUILD_REGION"],
            "--project",project,"--gcs-source-staging-dir","gs://"+env["SOURCE_BUCKET"]+"/input",
            "--suppress-logs","--quiet"
        ],check=True)


if __name__=="__main__":
    main()
