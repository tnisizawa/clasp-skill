# Clasp (GAS Project Management) — English Translation

> **Note**: This is an English translation for human readers. Agents load `SKILL.md` (Japanese). The detailed procedures live in `references/` (Japanese). When `SKILL.md` changes, update this file in the same commit.

A skill for operating Google Apps Script from the CLI.

## Reference Index

Read the relevant file for your use case.

| What you want to do | Reference |
|---|---|
| Pre-check the manifest and scopes in PowerShell | `references/powershell-preflight.md` (Japanese) |
| **Push code** | [Regular push procedure](references/push.md) (Japanese) |
| First-time setup / install / `clasp login` | `references/setup.md` (Japanese) |
| Connect to a GAS project (initial connection / Case A/B decision) | `references/init.md` (Japanese) |
| Pull changes from the web editor (`clasp pull` / daily sync) | `references/pull.md` (Japanese) |
| Push a distribution build for multiple environments (dev/release; separate project per scriptId) | `references/deploy-dist.md` (Japanese) |
| Deploy / rollback / version revert (library / web app) | `references/deploy.md` (Japanese) |
| ⚠️ Update a web app (careful mode) | `references/deploy.md`, "Checklist for updating a web app" section |
| Separate dev (@HEAD) and prod (pinned version) in one project | `references/deploy.md`, "Separating dev / prod in one project" section |
| GAS web app iframe issues / image display | `references/webapp.md` (Japanese) |
| Fetch execution logs with `clasp logs` | `references/logs.md` (Japanese) |

---

## Entry Point for Pushing

Follow the [regular push procedure](references/push.md): settle the target environment and its config first. Then, using the same authentication as the selected config, check `appsscript.json`, `.claspignore`, and the files to be pushed, and run `run_clasp_push.py`. Before updating a published web app, complete the [manifest check against the published version](references/deploy.md#push前に公開版のmanifestと照合する) first. If you deleted or renamed files, confirm with `verify_remote_parity.py` after the push that local and remote match.

In outline, the push procedure is:

1. Resolve the project-local clasp user (`.clasp-user`, first line) and pass `--user` to every `clasp` command.
2. Check or create `appsscript.json` (time zone, runtime `V8`, and the `oauthScopes` your code needs).
3. Choose and check the config file (`.clasp.json`, or the one for the target environment) and pass it to `run_clasp_push.py --project`.
4. Check `.claspignore` (what is excluded from the push, e.g. docs and tests; a custom file replaces clasp's default exclusions).
5. Run the push through `run_clasp_push.py`, then verify the result.

If a run fails with a permission error for an API such as `FormApp` or `DriveApp`, add the missing scope to `oauthScopes` in `appsscript.json` and push again; the user will see a re-authorization dialog the next time they run the function.

## Deployment Type Decision (Required)

**When asked to deploy, always determine the type before choosing a procedure.**

| Type | Identifying Hint | Update Procedure |
|------|-----------|---------|
| **Library** | No `doGet`/`doPost` | Update via CLI with `clasp deploy -i <id>` → `references/deploy.md` |
| **Web App** | Has `doGet`/`doPost` | Existing deployments can be updated via CLI. Follow the "Checklist for updating a web app" in `references/deploy.md`, and verify the existing URL after the update |

**Initial web app creation, execution user settings, and access permission changes must be done in the GAS UI.** To reflect new code in an existing URL, use `clasp update-deployment <id>` or `clasp deploy -i <id>`, but always open the public URL to verify after updating.
