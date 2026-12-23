import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import bootstrap
import build
import connect
import gpu
import team


class TeamTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.script = self.root / "a file.py"
        self.script.write_text("print(123)")

    def test_first_login_help_in_clean_profile(self):
        with patch.dict(os.environ):
            team.isolate(self.root)
            help_text = team.cli("auth", "login", "--help", capture_output=True, timeout=45)
            self.assertEqual(help_text.returncode, 0)
            self.assertIn(b"--force", help_text.stdout)
            self.assertNotIn(b"Authentication required", help_text.stdout + help_text.stderr)

    def test_preview_and_cancel_never_submit(self):
        with patch.object(gpu, "approve", return_value=False) as approve, \
                patch.object(subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()) as out:
            gpu.run("example", self.script, True)
            info = json.loads(out.getvalue())
            self.assertTrue(info["is_private"] and info["enable_gpu"])
            self.assertFalse(info["enable_internet"])
            approve.assert_not_called()
            with self.assertRaises(SystemExit):
                gpu.run("example", self.script)
            run.assert_not_called()

    def test_only_reviewed_bytes_and_metadata_are_staged(self):
        def accept(*args):
            self.script.write_text("print(456)")
            return True

        def inspect(cmd, cwd, **kw):
            folder = Path(cwd)
            self.assertEqual(sorted(p.name for p in folder.iterdir()), ["kernel-metadata.json", "main.py"])
            self.assertEqual((folder / "main.py").read_text(), "print(123)")
        with patch.object(gpu, "approve", side_effect=accept), \
                patch.object(subprocess, "run", side_effect=inspect) as run:
            gpu.run("example", self.script)
            run.assert_called_once()

    def test_cross_project_reuse_and_account_boundary(self):
        with patch.dict(os.environ, {"KAGGLE_KEY": "dummy"}), \
                patch.object(Path, "home", return_value=self.root), \
                patch.object(team, "account", return_value="example") as owner:
            for project in ("first", "second"):
                directory = self.root / project
                directory.mkdir()
                with contextlib.chdir(directory):
                    if project == "first":
                        with patch.object(sys, "argv", ["team", "remember-drive"]):
                            team.main()
                    else:
                        with patch.object(sys, "argv", ["team", "check"]), \
                                contextlib.redirect_stdout(io.StringIO()) as out:
                            team.main()
                            self.assertIn("previously confirmed", out.getvalue())
                            owner.return_value = "another"
                            team.main()
                            self.assertIn("No local confirmation", out.getvalue())
            self.assertNotIn("KAGGLE_KEY", os.environ)
            self.assertEqual(owner.call_args_list[0], owner.call_args_list[1])
            with patch.object(sys, "argv", ["team", "run", "example", str(self.script)]), \
                    self.assertRaises(SystemExit):
                team.main()

    def test_bootstrap_reuses_environment(self):
        with patch.object(bootstrap, "DATA", self.root), patch.object(bootstrap, "PY", Path(sys.executable)), \
                patch.object(subprocess, "run") as run:
            bootstrap.bootstrap()
            run.reset_mock()
            bootstrap.bootstrap()
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][-1], "doctor")

    def test_private_drive_create_reuse_and_shared_consent(self):
        session = Mock()
        folder = dict(id="test", name="Example", shared=False, ownedByMe=True, trashed=False, mimeType=connect.FOLDER_TYPE)
        session.get.return_value.json.return_value = {"files": []}
        session.post.return_value.json.return_value = folder
        with patch.object(connect.messagebox, "askyesno", return_value=True):
            self.assertEqual(connect.folder_id(session), ("test", False))
        session.get.return_value.json.return_value = {"files": [folder]}
        self.assertEqual(connect.folder_id(session), ("test", False))
        session.post.assert_called_once()
        folder["shared"] = True
        with patch.object(connect.messagebox, "askyesno", return_value=False), self.assertRaises(SystemExit):
            connect.folder_id(session)
        with patch.object(connect.messagebox, "askyesno", return_value=True):
            self.assertEqual(connect.folder_id(session), ("test", True))
        folder["ownedByMe"] = False
        with self.assertRaises(ValueError):
            connect.folder_id(session)

    def test_shared_write_requires_approval_for_exact_folder(self):
        with patch.dict(sys.modules, {"torch": Mock()}):
            import training
        drive = object.__new__(training.Drive)
        drive.root = drive.folder = "current"
        drive.warned = False
        drive.call = Mock()
        drive.call.return_value.json.return_value = dict(
            trashed=False, shared=True, ownedByMe=True, mimeType=connect.FOLDER_TYPE)
        for approval in (None, "different"):
            drive.shared_approval = approval
            with self.assertRaises(PermissionError):
                drive.status({"run": "example"})
        self.assertTrue(all(call.args[0] == "GET" for call in drive.call.call_args_list))
        drive.shared_approval = drive.folder
        drive.check_folder()

    def test_separate_projects_and_automatic_folder_reuse(self):
        one = self.root / "one" / "same"
        two = self.root / "two" / "same"
        for directory in (one, two):
            directory.mkdir(parents=True)
        first = build.project_id(one, self.root)
        self.assertEqual(first, build.project_id(one, self.root))
        second = build.project_id(two, self.root)
        self.assertNotEqual(first, second)
        with patch.dict(sys.modules, {"torch": Mock()}):
            import training
        drive = object.__new__(training.Drive)
        drive.root = "parent"
        folders = {}
        def request(method, url, **kwargs):
            response = Mock()
            if method == "POST":
                payload = kwargs["json"]
                self.assertEqual(payload["parents"], ["parent"])
                identity = payload["appProperties"]["teamProject"]
                self.assertNotIn(identity, folders)
                folders[identity] = "child" + str(len(folders))
            else:
                response.json.return_value = {"files": [{"id": value} for key, value in folders.items()
                                             if key in kwargs["params"]["q"]]}
            return response
        drive.call = request
        self.assertEqual(drive.project_folder(first), "child0")
        self.assertEqual(drive.project_folder(first), "child0")
        self.assertEqual(drive.project_folder(second), "child1")

    def test_shared_project_consent(self):
        with patch.dict(sys.modules, {"torch": Mock()}):
            import training
        drive = object.__new__(training.Drive)
        drive.root, drive.folder = "root", "project"
        drive.warned = False
        drive.shared_approval = drive.approved_project = None
        drive.call = Mock()
        drive.call.return_value.json.return_value = dict(
            parents=["root"], trashed=False, shared=True, ownedByMe=True, mimeType=connect.FOLDER_TYPE)
        secrets = Mock()
        with patch.dict(sys.modules, {"kaggle_secrets": secrets}):
            secret = secrets.UserSecretsClient.return_value.get_secret
            secret.return_value = "other"
            with self.assertRaises(PermissionError):
                drive.check_folder()
            secret.return_value = "project"
            drive.check_folder()
            secret.assert_called_with("CODEX_SHARED_FOLDER")

    def test_notebook_is_clean_and_exclusive(self):
        build.build(self.script, self.root, self.root, experiment_name="linear-sum-adam")
        cells = json.loads(self.script.with_suffix(".ipynb").read_text())["cells"]
        self.assertIn('EXPERIMENT_NAME = "linear-sum-adam"', "".join(cells[0]["source"]))
        self.assertEqual(len(cells), 2)
        for cell in cells:
            self.assertEqual(cell["outputs"], [])
            compile("".join(cell["source"]), "cell", "exec")
        with self.assertRaises(FileExistsError):
            build.build(self.script, self.root, self.root, experiment_name="linear-sum-adam")


if __name__ == "__main__":
    unittest.main()
