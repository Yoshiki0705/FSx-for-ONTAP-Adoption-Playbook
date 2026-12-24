"""The scripts under `examples/aws-context/` must refuse bad input before touching AWS.

Why this exists
---------------
`deploy.sh` creates an Amazon FSx for NetApp ONTAP file system that bills by the hour, and
`teardown.sh` deletes an environment. Both run against a reader's own account, and both were first
verified by hand. A hand verification leaves no artifact, so the next edit has nothing protecting
the guards that matter here:

1. **Refusal.** A missing Region, an invalid name, a Region where AWS Context is not available, and
   `--apply` without the second acknowledgement flag on `teardown.sh` must exit non-zero with a
   message that names what is wrong.
2. **Refusal happens BEFORE any AWS call.** A fake `aws` goes first on PATH and records being
   called. An arguments check that quietly makes an API call is not an arguments check.
3. **The plan call changes nothing.** `deploy.sh` and `teardown.sh` without `--apply` print what
   they would do and exit 0 without calling AWS.

`--help` is asserted to exit 0 separately: a usage screen that exits non-zero trains readers to
ignore exit codes from these scripts.

None of this needs an AWS account. What it cannot show is that the scripts work against AWS; that
is what the live run in the example's README records.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "examples" / "aws-context"

# Well-formed IDs that point at nothing. A new file system needs a VPC and a subnet, and a case that
# is about something else should not fail on their absence.
NETWORK = [
    "--vpc-id",
    "vpc-0123456789abcdef0",
    "--subnet-id",
    "subnet-0123456789abcdef0",
]

# A fake that records that it ran, then fails. Failing is deliberate: if a script does reach it,
# the script should not then proceed as though the call succeeded.
FAKE_TOOL = """\
#!/bin/sh
echo "$0 $*" >> "$MARKER_FILE"
exit 1
"""


class AwsContextScriptRefusals(unittest.TestCase):
    """Every case runs the real script with a fake AWS CLI and jq first on PATH."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.bindir = tmp / "bin"
        self.bindir.mkdir()
        self.marker = tmp / "called.txt"
        self.state = tmp / "state"
        for tool in ("aws", "jq"):
            path = self.bindir / tool
            path.write_text(FAKE_TOOL)
            path.chmod(0o755)
        self.addCleanup(self._tmp.cleanup)

    def run_script(
        self, name: str, *args: str, region: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env["PATH"] = f"{self.bindir}:{env.get('PATH', '')}"
        env["MARKER_FILE"] = str(self.marker)
        env["CTX_STATE_DIR"] = str(self.state)
        # The Region comes from the case, never from the machine running the test.
        for key in ("AWS_REGION", "AWS_DEFAULT_REGION", "AWS_CLI"):
            env.pop(key, None)
        if region is not None:
            env["AWS_REGION"] = region
        return subprocess.run(
            ["bash", str(EXAMPLE / name), *args],
            capture_output=True,
            text=True,
            env=env,
            timeout=120,
            check=False,
        )

    def assert_no_aws_call(self, label: str) -> None:
        if self.marker.exists():
            self.fail(
                f"{label}: the script invoked an external tool before refusing. "
                f"Calls recorded:\n{self.marker.read_text()}"
            )

    # ------------------------------------------------------------------ deploy.sh
    def test_deploy_requires_a_region_and_makes_no_call(self) -> None:
        result = self.run_script("deploy.sh", "--apply")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("--region", result.stderr)
        self.assert_no_aws_call("deploy.sh without a Region")

    def test_deploy_refuses_a_region_without_aws_context(self) -> None:
        result = self.run_script(
            "deploy.sh", "--region", "ap-northeast-1", *NETWORK, "--apply"
        )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("not generally available", result.stderr)
        self.assertIn("us-east-1", result.stderr)
        self.assert_no_aws_call("deploy.sh in a Region without AWS Context")

    def test_deploy_refuses_invalid_names_and_ids(self) -> None:
        cases = [
            (["--name-prefix", "Bad-Prefix", *NETWORK], "--name-prefix"),
            (["--stack-name", "1bad", *NETWORK], "--stack-name"),
            (["--existing-volume-id", "vol-123"], "--existing-volume-id"),
            (
                ["--vpc-id", "not-a-vpc", "--subnet-id", "subnet-0123456789abcdef0"],
                "--vpc-id",
            ),
            (["--vpc-id", "vpc-0123456789abcdef0"], "--subnet-id"),
            (["--subnet-id", "subnet-0123456789abcdef0"], "--vpc-id"),
            ([], "--vpc-id"),
        ]
        for extra, expected in cases:
            with self.subTest(args=extra):
                result = self.run_script(
                    "deploy.sh", "--region", "us-east-1", "--apply", *extra
                )
                self.assertNotEqual(0, result.returncode)
                self.assertIn(expected, result.stderr)
                self.assert_no_aws_call(f"deploy.sh {extra}")

    def test_deploy_rejects_unknown_argument(self) -> None:
        result = self.run_script("deploy.sh", "--not-a-flag")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("unknown argument", result.stderr)
        self.assert_no_aws_call("deploy.sh with an unknown flag")

    def test_deploy_flag_without_value_is_refused(self) -> None:
        result = self.run_script("deploy.sh", "--region")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("needs a value", result.stderr)
        self.assert_no_aws_call("deploy.sh with a flag missing its value")

    def test_deploy_with_an_existing_volume_needs_no_network(self) -> None:
        result = self.run_script(
            "deploy.sh",
            "--region",
            "us-east-1",
            "--existing-volume-id",
            "fsvol-0123456789abcdef0",
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("access point only", result.stdout)
        self.assert_no_aws_call("deploy.sh plan for an existing volume")

    def test_deploy_without_apply_prints_the_plan_and_calls_nothing(self) -> None:
        result = self.run_script("deploy.sh", "--region", "us-east-1", *NETWORK)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Plan", result.stdout)
        self.assertIn("--apply", result.stdout)
        self.assertIn("bills by the hour", result.stdout)
        self.assert_no_aws_call("deploy.sh plan")

    def test_deploy_plan_names_the_account_wide_setting(self) -> None:
        # The setting that touches the whole account must be visible before anything is created.
        result = self.run_script("deploy.sh", "--region", "us-east-1", *NETWORK)
        self.assertIn("auto-discovery", result.stdout)

    def test_deploy_help_exits_zero(self) -> None:
        result = self.run_script("deploy.sh", "--help")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("--enable-glue-auto-discovery", result.stdout)
        self.assert_no_aws_call("deploy.sh --help")

    # ------------------------------------------------------------------ verify.sh
    def test_verify_requires_a_region_and_makes_no_call(self) -> None:
        result = self.run_script("verify.sh")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("--region", result.stderr)
        self.assert_no_aws_call("verify.sh without a Region")

    def test_verify_refuses_without_a_saved_environment(self) -> None:
        result = self.run_script("verify.sh", "--region", "us-east-1")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("deploy.sh", result.stderr)
        self.assert_no_aws_call("verify.sh before deploy.sh")

    def test_verify_rejects_a_non_numeric_wait(self) -> None:
        result = self.run_script(
            "verify.sh", "--region", "us-east-1", "--graph-wait", "soon"
        )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("--graph-wait", result.stderr)
        self.assert_no_aws_call("verify.sh with a bad wait")

    def test_verify_help_exits_zero(self) -> None:
        result = self.run_script("verify.sh", "--help")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("--graph-wait", result.stdout)

    # ------------------------------------------------------------------ teardown.sh
    def test_teardown_requires_a_region_and_makes_no_call(self) -> None:
        result = self.run_script(
            "teardown.sh", "--apply", "--i-understand-this-deletes"
        )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("--region", result.stderr)
        self.assert_no_aws_call("teardown.sh without a Region")

    def test_teardown_apply_needs_the_second_flag(self) -> None:
        result = self.run_script("teardown.sh", "--region", "us-east-1", "--apply")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("--i-understand-this-deletes", result.stderr)
        self.assert_no_aws_call("teardown.sh --apply without the acknowledgement")

    def test_teardown_second_flag_alone_deletes_nothing(self) -> None:
        result = self.run_script(
            "teardown.sh", "--region", "us-east-1", "--i-understand-this-deletes"
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Plan", result.stdout)
        self.assert_no_aws_call("teardown.sh with only the acknowledgement")

    def test_teardown_without_apply_prints_the_plan_and_calls_nothing(self) -> None:
        result = self.run_script("teardown.sh", "--region", "us-east-1")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Plan", result.stdout)
        self.assert_no_aws_call("teardown.sh plan")

    def test_teardown_rejects_an_invalid_prefix(self) -> None:
        result = self.run_script(
            "teardown.sh",
            "--region",
            "us-east-1",
            "--name-prefix",
            "Bad-Prefix",
            "--apply",
            "--i-understand-this-deletes",
        )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("--name-prefix", result.stderr)
        self.assert_no_aws_call("teardown.sh with a bad prefix")

    def test_teardown_help_exits_zero(self) -> None:
        result = self.run_script("teardown.sh", "--help")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("--i-understand-this-deletes", result.stdout)


class TemplateShape(unittest.TestCase):
    """Facts about the template that the scripts rely on, checked without parsing YAML.

    The scripts read stack outputs by name. A renamed output would not fail anywhere until a
    reader's twenty-minute deploy had finished, so the names are held here.
    """

    OUTPUTS_USED_BY_SCRIPTS = (
        "AccessPointAlias",
        "ControlBucketName",
        "CrawlerFsx",
        "CrawlerControl",
        "KnowledgeBaseS3Id",
        "KnowledgeBaseS3Arn",
        "KnowledgeBaseS3DataSourceId",
        "KnowledgeBaseCustomId",
        "KnowledgeBaseCustomArn",
        "KnowledgeBaseCustomDataSourceId",
        "KnowledgeBaseCustomAclId",
        "KnowledgeBaseCustomAclArn",
        "KnowledgeBaseCustomAclDataSourceId",
        "ContextGlueIngestionRoleArn",
        "ContextGlueDataAccessRoleArn",
        "ContextKbIngestionRoleArn",
        "ContextKbDataAccessRoleArn",
        "VerifierRoleArn",
    )

    def test_every_output_the_scripts_read_is_declared(self) -> None:
        template = (EXAMPLE / "template.yaml").read_text()
        outputs = template.split("\nOutputs:\n", 1)[1]
        for name in self.OUTPUTS_USED_BY_SCRIPTS:
            with self.subTest(output=name):
                self.assertIn(f"\n  {name}:\n", "\n" + outputs)
                used = any(
                    f"out {name}" in (EXAMPLE / script).read_text()
                    or f"$(out {name})" in (EXAMPLE / script).read_text()
                    for script in ("deploy.sh", "verify.sh", "teardown.sh")
                )
                self.assertTrue(used, f"{name} is declared but no script reads it")

    def test_the_template_creates_no_network(self) -> None:
        # The audit forbids literal private addresses, and creating a network here would need one.
        # More to the point, reuse comes first: the file system goes into the VPC the reader names.
        template = (EXAMPLE / "template.yaml").read_text()
        for resource_type in (
            "AWS::EC2::VPC",
            "AWS::EC2::Subnet",
            "AWS::EC2::InternetGateway",
        ):
            with self.subTest(resource_type=resource_type):
                self.assertNotIn(f"Type: {resource_type}\n", template)

    def test_no_context_resource_type_is_assumed_to_exist(self) -> None:
        # The README states that no AWS::Context::* resource type was found. If one appears in the
        # template, that statement is wrong and the README has to change with it.
        template = (EXAMPLE / "template.yaml").read_text()
        self.assertNotIn("Type: AWS::Context::", template)


if __name__ == "__main__":
    unittest.main()
