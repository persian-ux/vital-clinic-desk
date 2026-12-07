# Windows setup repair — 17 October 2026

The reported failure occurred while creating the npm process with the project's frontend directory as its working directory. Windows error 267 means that a directory name was rejected. The traceback alone does not prove whether the frontend folder was missing, partly extracted or otherwise unavailable on that computer. The shipped archive was inspected and contains the complete frontend.

This update checks the frontend before creating a virtual environment or installing packages, reports incomplete extraction clearly, and launches npm/Next through the Node executable and their JavaScript entry points instead of launching npm.cmd directly. Argument lists preserve spaces and avoid shell interpolation. ZIP directory entries are explicit for extraction tools.

## Apply to the existing installation

Close any running project servers. Save `Vital_ClinicDesk_NextJS_WindowsFix.zip` in Downloads with that exact filename. For the folder shown in the reported traceback, run this in PowerShell:

```powershell
$archive = Join-Path $env:USERPROFILE 'Downloads\Vital_ClinicDesk_NextJS_WindowsFix.zip'
$destination = Join-Path $env:USERPROFILE 'Downloads\Vital_ClinicDesk_NextJS_Secured'

py -m zipfile -e "$archive" "$destination"
if ($LASTEXITCODE -ne 0) { throw 'Extraction failed. Read the error above before continuing.' }

Set-Location -LiteralPath (Join-Path $destination 'Vital-ClinicDesk')
Test-Path .\frontend\package.json
.\setup_local.cmd
```

The Test-Path result should be True. This extraction updates source files and restores the frontend folder. The archive does not contain your real `.env`, virtual environment, database or private media, so those remain in place. Setup preserves an existing `.env` and resumes installation/migrations. Use the migration database account until setup succeeds; then switch to the limited runtime account as documented.

After setup completes:

```powershell
.\start_local.cmd
```

Open http://localhost:3000.

## Verification

Eight focused launcher regression tests passed: missing frontend before side effects, a file in place of a directory, partial extraction, paths containing spaces, Windows Node/npm directory layout, missing npm CLI, unsupported Node and missing Next dependencies. Real npm and Next CLI execution also passed. The revised combined launcher passed local login, database connectivity, worker heartbeat and Ctrl+C cleanup on Linux. Native Windows execution has not been performed here.

Run the focused tests with `python -m unittest tests.test_launchers -v`.
