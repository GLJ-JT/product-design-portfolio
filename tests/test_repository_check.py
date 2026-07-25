import tempfile
import unittest
from pathlib import Path

from scripts.repository_check import audit_repository


class RepositoryCheckTests(unittest.TestCase):
    def audit(self, files, public_pages=("index.html",)):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative_path, content in files.items():
                path = root / relative_path
                path.parent.mkdir(parents=True, exist_ok=True)
                if isinstance(content, bytes):
                    path.write_bytes(content)
                else:
                    path.write_text(content, encoding="utf-8")

            return audit_repository(root, list(files), public_pages=public_pages)

    def test_reports_missing_local_reference(self):
        findings = self.audit({"index.html": '<img src="assets/missing.png" alt="">'})

        self.assertTrue(any(finding.code == "missing-reference" for finding in findings))

    def test_rejects_authoring_residue(self):
        findings = self.audit(
            {
                "index.html": "<!doctype html><title>Portfolio</title>",
                "notes/internal-prd.md": "Private planning notes",
            }
        )

        self.assertTrue(any(finding.code == "blocked-path" for finding in findings))

    def test_reports_secrets_without_echoing_them(self):
        secret = "sk-" + "proj-" + "1234567890abcdefghijklmnopqrstuvwxyz"
        findings = self.audit(
            {
                "index.html": (
                    "<script>const " + "api_key" + f' = "{secret}";</script>'
                )
            }
        )

        rendered = "\n".join(str(finding) for finding in findings)
        self.assertIn("potential-secret", rendered)
        self.assertNotIn(secret, rendered)

    def test_requires_exact_confidential_alias_format(self):
        findings = self.audit(
            {"index.html": "<p>AI " + "compliance - confidential</p>"}
        )

        self.assertTrue(
            any(finding.code == "confidential-alias-format" for finding in findings)
        )

    def test_accepts_the_approved_confidential_alias(self):
        findings = self.audit(
            {"index.html": "<p>AI Compliance - Confidential</p>"}
        )

        self.assertFalse(
            any(finding.code == "confidential-alias-format" for finding in findings)
        )

    def test_rejects_unreferenced_assets(self):
        findings = self.audit(
            {
                "index.html": "<!doctype html><title>Portfolio</title>",
                "assets/orphan.png": b"not-a-real-image",
            }
        )

        self.assertTrue(any(finding.code == "orphan-asset" for finding in findings))

    def test_rejects_unapproved_html_entry_point(self):
        findings = self.audit(
            {
                "index.html": "<!doctype html><title>Portfolio</title>",
                "private-preview.html": (
                    '<script src="private-preview.js"></script>'
                    '<img src="assets/private-preview.png" alt="">'
                ),
                "private-preview.js": "document.body.dataset.preview = 'true';",
                "assets/private-preview.png": b"not-a-real-image",
            }
        )

        self.assertTrue(
            any(finding.code == "unapproved-public-page" for finding in findings)
        )
        self.assertTrue(
            any(
                finding.code == "orphan-runtime-file"
                and finding.path == "private-preview.js"
                for finding in findings
            )
        )
        self.assertTrue(
            any(
                finding.code == "orphan-asset"
                and finding.path == "assets/private-preview.png"
                for finding in findings
            )
        )

    def test_scans_secret_patterns_in_unknown_text_extensions(self):
        secret = "sk-" + "proj-" + "abcdefghijklmnopqrstuvwxyz1234567890"
        findings = self.audit(
            {
                "index.html": "<!doctype html><title>Portfolio</title>",
                ".env.example": "API_TOKEN=" + secret,
            }
        )

        self.assertTrue(any(finding.code == "potential-secret" for finding in findings))

    def test_scans_secret_patterns_in_binary_assets(self):
        secret = "sk-" + "proj-" + "abcdefghijklmnopqrstuvwxyz1234567890"
        findings = self.audit(
            {
                "index.html": '<a href="assets/Joe_Tao_Resume.pdf">Resume</a>',
                "assets/Joe_Tao_Resume.pdf": b"%PDF-1.4\n" + secret.encode("ascii"),
            }
        )

        self.assertTrue(any(finding.code == "potential-secret" for finding in findings))

    def test_checks_confidential_alias_format_in_filenames(self):
        findings = self.audit(
            {
                "index.html": "<!doctype html><title>Portfolio</title>",
                "AI " + "compliance - confidential-notes.txt": "Public-safe note",
            }
        )

        self.assertTrue(
            any(finding.code == "confidential-alias-format" for finding in findings)
        )

    def test_requires_the_hyphen_in_confidential_alias(self):
        findings = self.audit(
            {"index.html": "<p>AI Compliance " + "Confidential</p>"}
        )

        self.assertTrue(
            any(finding.code == "confidential-alias-format" for finding in findings)
        )

    def test_detects_unquoted_secret_assignments(self):
        findings = self.audit(
            {
                "index.html": "<!doctype html><title>Portfolio</title>",
                ".env.example": "CLIENT_" + "SECRET=abcdefghijklmnopqrstuvwxyz123456",
            }
        )

        self.assertTrue(any(finding.code == "potential-secret" for finding in findings))

    def test_rejects_files_outside_the_explicit_repository_allowlist(self):
        findings = self.audit(
            {
                "index.html": "<!doctype html><title>Portfolio</title>",
                "private-notes.txt": "No obvious secret, but not part of the public repository.",
            }
        )

        self.assertTrue(any(finding.code == "unapproved-file" for finding in findings))

    def test_ignores_package_lock_tool_paths(self):
        findings = self.audit(
            {
                "index.html": "<!doctype html><title>Portfolio</title>",
                "package-lock.json": '{"bin": {"playwright": "cli.js"}}',
            }
        )

        self.assertFalse(any(finding.code == "missing-reference" for finding in findings))

    def test_does_not_treat_javascript_url_constructor_as_css(self):
        findings = self.audit(
            {
                "index.html": '<script src="shared/navigation.js"></script>',
                "shared/navigation.js": "new URL(link.href, window.location.href);",
            }
        )

        self.assertFalse(any(finding.code == "missing-reference" for finding in findings))

    def test_resolves_site_paths_in_javascript_from_the_public_root(self):
        findings = self.audit(
            {
                "index.html": '<script src="shared/navigation.js"></script>',
                "shared/navigation.js": 'const resume = "assets/resume.pdf";',
                "assets/resume.pdf": b"public resume",
            }
        )

        self.assertFalse(any(finding.code == "missing-reference" for finding in findings))


if __name__ == "__main__":
    unittest.main()
