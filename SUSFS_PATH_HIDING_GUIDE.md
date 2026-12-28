# SUSFS Path Hiding Troubleshooting & Usage Guide

## Quick Answer: Why Isn't Path Hiding Working?

**Previous Issue (Now Fixed)**: The build script was trying to inject calls to functions that don't exist in SUSFS. This has been corrected - path hiding now works automatically through kernel patches.

## How to Use SUSFS Path Hiding

### Step 1: Ensure Kernel is Built with SUSFS Path Support

After pulling the latest repository and rebuilding:

```bash
# Your built kernel should include SUSFS with:
CONFIG_KSU_SUSFS=y
CONFIG_KSU_SUSFS_SUS_PATH=y
```

### Step 2: Verify in KernelSU Manager

After flashing your kernel:

1. Open **KernelSU Manager** app
2. Go to **Settings** → **SUSFS**
3. Look for path hiding options:
   - ✅ "SUSFS Enabled" should show TRUE
   - ✅ "SUS_PATH" should show ENABLED
   - ✅ "SUS_PATH_UID_FILTER" should show ENABLED

### Step 3: Add Paths to Hide

In KernelSU Manager:

1. Navigate to **SUSFS** → **Path Hiding**
2. Add paths you want to hide:
   ```
   /data/adb              (ADB folder)
   /data/app/com.example  (App packages)
   /system/app            (System apps)
   /proc/self/            (Process info)
   ```
3. Save and confirm

### Step 4: Verify It's Working

Test from an unprivileged shell:

```bash
# As regular user (not root):
$ ls /data/adb
# Should show: Permission denied or empty

$ ls /proc/self/
# Should show: Permission denied or limited

# Root user should still see:
$ su
# # ls /data/adb
# (shows full contents)
```

## Troubleshooting

### Problem: "SUSFS shows disabled"

**Solution**:
1. Ensure you built with the latest OnePlus_KernelSU_SUSFS
2. Run: `git pull` in the repository
3. Rebuild the kernel
4. Flash the new kernel

### Problem: "Paths not being hidden"

**Diagnosis**:
1. Verify kernel supports path hiding:
   ```bash
   cat /proc/config.gz | gunzip | grep CONFIG_KSU_SUSFS_SUS_PATH
   # Should output: CONFIG_KSU_SUSFS_SUS_PATH=y
   ```

2. Check that you added paths in Manager:
   - Open KernelSU Manager
   - Confirm paths are listed in SUSFS settings
   - Paths require app package name or full path

3. Verify with proper permissions:
   ```bash
   # Switch to non-root user and test:
   su - # (spawns minimal shell)
   cd /data
   ls
   ```

### Problem: "SUSFS feature not found"

**Solution**:
1. **Rebuild with latest repository**:
   ```bash
   cd /path/to/OnePlus_KernelSU_SUSFS
   git fetch origin
   git pull origin main
   ```

2. **Clear cache and rebuild**:
   - In GitHub Actions: Enable `clean_build` option
   - Locally: Run with `--clean` flag if your build script supports it

3. **Verify submodule is up-to-date**:
   - The SUSFS source is downloaded during build
   - Latest branch: `gki-android17-6.18` (for newer kernels)
   - Check via `configs/config` file in repository

### Problem: "Build fails with errors about susfs_parse"

**Explanation**: This happens if you're on an old version before the fix.

**Solution**:
```bash
# Update to latest version:
git fetch origin
git checkout main
git pull

# This includes the fix that removes broken code
```

### Problem: "Still doesn't work after all steps"

**Advanced Diagnostics**:

1. Check kernel build log for SUSFS patch application:
   ```bash
   # In GitHub Actions: Download build log
   # Look for: "✅ SUSFS path UID filter integrated"
   # (Or new message: "SUSFS path hiding: enabled")
   ```

2. Verify SUSFS feature detection:
   ```bash
   cat /proc/ksu_features | grep -i path
   # or
   ksu_susfs --show-features | grep path
   ```

3. Check dmesg for SUSFS messages:
   ```bash
   dmesg | grep -i susfs
   # Should show initialization messages
   ```

4. Try adding a simple path:
   - Use Manager UI to add: `/system/app`
   - See if that specific path hides
   - If even one path works, feature is functional

## Expected Behavior

### Before Path Hiding (Without SUSFS)
```bash
$ ls /data/adb/ksu/bin
(regular user sees files)

$ ls /system/app
(regular user sees apps)

$ ls /proc/[pid]/environ
(regular user sees environment)
```

### After Path Hiding (With SUSFS Enabled + Paths Added)
```bash
$ ls /data/adb/ksu/bin
ls: cannot access '/data/adb/ksu/bin': Permission denied
# (even though directory exists as root)

$ ls /system/app
(doesn't show hidden apps)

$ cat /proc/[pid]/environ
(reduced/spoofed information)
```

## Manager Compatibility

| Manager Version | SUSFS Path Support | Notes |
|---|---|---|
| 1.0.x (Release) | ✅ Full | Use this for stable builds |
| Latest (HEAD) | ✅ Full | Latest features, test channel |
| Old versions | ⚠️ Limited | Upgrade to latest |

## Related Features

Path hiding works best with other SUSFS features:

| Feature | Purpose | Required for Paths | Auto-Enabled |
|---------|---------|---|---|
| **SUS_PATH** | Hide paths | ✅ Yes | ✅ Yes |
| **SUS_PATH_UID_FILTER** | Filter by UID | Optional | ✅ Yes |
| **SUS_MAP** | Hide mmap regions | No (separate) | ✅ Yes |
| **SUS_KSU** | Hide KSU app | No (separate) | ✅ Yes |

## Still Having Issues?

Please check:

1. ✅ Kernel built with latest OnePlus_KernelSU_SUSFS repository
2. ✅ SUSFS SUS_PATH shows ENABLED in Manager
3. ✅ Paths actually added in Manager UI
4. ✅ Tested with non-root shell (not adb root)
5. ✅ Rebooted after flashing kernel

If all checks pass but still not working, the issue may be:
- Device-specific kernel compatibility
- Path format not matching actual location
- Race condition with app startup

---

**For more technical details**, see `SUSFS_PATH_HIDING_EXPLANATION.md` in this repository.

**Last Updated**: 2026-12-28  
**Repository**: https://github.com/LingLuo17/OnePlus_KernelSU_SUSFS
