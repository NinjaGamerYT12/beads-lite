import unittest
import sys
import os
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from statepack import context_packer, security_shield, minifier


class TestSecurityShield(unittest.TestCase):
    def test_redact_aws_key(self):
        line = 'AWS_SECRET_ACCESS_KEY = "mysecretkey123"\n'
        safe = security_shield.scan_line(line)
        self.assertIn("[REDACTED_BY_STATEPACK_SECURITY_SHIELD]", safe)
        self.assertNotIn("mysecretkey123", safe)

    def test_redact_jwt_secret(self):
        line = "JWT_SECRET = 'supersecret'\n"
        safe = security_shield.scan_line(line)
        self.assertIn("[REDACTED_BY_STATEPACK_SECURITY_SHIELD]", safe)
        self.assertNotIn("supersecret", safe)

    def test_redact_private_key_block(self):
        line = "-----BEGIN RSA PRIVATE KEY-----\n"
        safe = security_shield.scan_line(line)
        self.assertIn("[REDACTED_BY_STATEPACK_SECURITY_SHIELD]", safe)

    def test_pass_normal_line(self):
        line = "x = 1\n"
        safe = security_shield.scan_line(line)
        self.assertEqual(safe, line)

    def test_scan_block(self):
        text = "a = 1\nAPI_KEY = 'sk-1234xyz'\nb = 2\n"
        safe = security_shield.scan_block(text)
        self.assertIn("[REDACTED_BY_STATEPACK_SECURITY_SHIELD]", safe)
        self.assertNotIn("sk-1234xyz", safe)
        self.assertIn("a = 1", safe)
        self.assertIn("b = 2", safe)


class TestContextPackerBlacklist(unittest.TestCase):
    def test_is_blacklisted_env(self):
        self.assertTrue(context_packer._is_blacklisted(".env"))
        self.assertTrue(context_packer._is_blacklisted("path/.env.local"))
        self.assertTrue(context_packer._is_blacklisted("subdir/.statepack/sessions.json"))

    def test_not_blacklisted_normal(self):
        self.assertFalse(context_packer._is_blacklisted("main.py"))
        self.assertFalse(context_packer._is_blacklisted("src/util.js"))


class TestContextPackerFileWalk(unittest.TestCase):
    def test_walk_project_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "src"))
            os.makedirs(os.path.join(tmp, ".statepack"))
            pyfile = os.path.join(tmp, "src", "main.py")
            with open(pyfile, "w") as f:
                f.write("x = 1\n")
            envfile = os.path.join(tmp, ".env")
            with open(envfile, "w") as f:
                f.write("SECRET=1\n")
            # .statepack should always be blacklisted
            statefile = os.path.join(tmp, ".statepack", "config.json")
            with open(statefile, "w") as f:
                f.write("{}\n")

            files = context_packer._walk_project_files(tmp)
            rels = [os.path.relpath(f, tmp) for f in files]
            self.assertIn("src/main.py", rels)
            self.assertNotIn(".env", rels)
            self.assertNotIn(".statepack/config.json", rels)


class TestMinifierWithPacker(unittest.TestCase):
    def test_python_minify_via_packer_format(self):
        src = "# comment\nimport os\n\n\ndef foo():\n    # inline\n    pass\n"
        out = minifier.minify_text(src, "test.py")
        self.assertNotIn("# comment", out)
        self.assertNotIn("# inline", out)
        self.assertIn("import os", out)
        self.assertIn("def foo():", out)
        self.assertIn("pass", out)


class TestSemanticRank(unittest.TestCase):
    def test_ranking(self):
        files = ["/dev/null/src/auth.py", "/dev/null/src/utils.py"]
        ranked = context_packer._semantic_rank(files, ["auth"])
        self.assertEqual(ranked[0], "/dev/null/src/auth.py")


if __name__ == "__main__":
    unittest.main()
