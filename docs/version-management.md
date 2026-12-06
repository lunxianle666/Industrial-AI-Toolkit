# Version management

Extract each release into a fresh directory. Compare the outer SHA-256 and run its verify.ps1. Use a separate installation root and retain the prior verified ZIP.

```powershell
.\backup.ps1 --home 'C:\Toolkit Lab' --archive 'C:\Backups\toolkit.zip'
.\update.ps1 --home 'C:\Toolkit Lab' --source 'C:\New Candidate'
.\verify.ps1 --home 'C:\Toolkit Lab'
.\toolkit.ps1 rollback --home 'C:\Toolkit Lab'
.\verify.ps1 --home 'C:\Toolkit Lab'
```

Create the backup parent first. Rollback exchanges the current and previous state. A subsequent state change, including enabling a module, can replace the previous pointer. Keep a backup before changes that need a longer rollback window. The backup is for the managed payload and pointers. External Python environments, project registrations, licensed inputs and local configuration follow their own restore steps.

Use uninstall.ps1 to detach the active entry while retaining the managed cache. Use restore.ps1 with a new directory to restore a verified managed backup. For a target computer, reinstall authorized prerequisite software, regenerate configuration paths and indexes, and verify each applicable module.
