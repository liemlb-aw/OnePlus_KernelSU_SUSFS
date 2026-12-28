# SUSFS Path Hiding Feature - How It Actually Works

## Problem Statement

Users reported that SUSFS path hiding (`susfs_path`) was not working, even though the KernelSU Manager showed the feature as "enabled and supported."

## Root Cause

A previous commit (`b6231cb`) attempted to fix SUSFS path hiding by injecting manager-side code that called non-existent SUSFS functions:

```python
# THESE FUNCTIONS DO NOT EXIST IN SUSFS:
susfs_parse_sus_path_app_strings()      # Not in upstream SUSFS
susfs_set_sus_path_uid_filter()         # Not in upstream SUSFS
```

The build action would try to inject these fake function calls into:
- `KernelSU/kernel/manager/pkg_observer.c`
- `KernelSU/kernel/extension/susfs.c` (FinaSU only)

Since the functions don't exist in the actual SUSFS codebase, the injections had no effect or caused errors.

## How SUSFS Path Hiding Actually Works

SUSFS path hiding is **not** implemented through manager-side parsing functions. Instead, it works through:

### 1. **Kernel Configuration** ✅
   - `CONFIG_KSU_SUSFS_SUS_PATH` - Master enable flag
   - When enabled during build, SUSFS kernel patches automatically add path hiding logic to:
     - `fs/open.c` - intercept path access
     - `fs/stat.c` - intercept stat operations  
     - `fs/proc/base.c` - intercept /proc access

### 2. **Runtime Path Registration** ✅
   - Manager application calls `susfs_add_sus_path()` ioctl
   - This registers paths that should be hidden from non-root processes
   - Kernel patches then intercept access to those paths

### 3. **What Works**
   - **Kernel side**: CONFIG_KSU_SUSFS_SUS_PATH enables all necessary patches ✅
   - **Manager side**: Manager calls `susfs_add_sus_path()` ioctl ✅
   - **No parsing needed**: Unlike priority_uid_filter, there's no manager-side string parsing

## What Was Wrong

The previous fix confused SUSFS path hiding with SUSFS priority UID filtering:

| Feature | Manager Init | Function Exists | Status |
|---------|-------------|-----------------|--------|
| **Priority UID Filter** | Needs `susfs_parse_priority_app_strings()` | ✅ Exists | ✅ Works |
| **Path Hiding** | ~~Needs `susfs_parse_sus_path_app_strings()`~~ | ❌ Does NOT exist | Was broken |

The fix tried to treat path hiding like priority filter, but they have different architectures.

## The Correct Fix

**Simply remove the broken code**. The kernel patches handle everything automatically:

```bash
# Before (broken):
- Try to inject susfs_parse_sus_path_app_strings() into manager
- Build fails because function doesn't exist
- Path hiding doesn't work

# After (correct):
- Trust kernel CONFIG_KSU_SUSFS_SUS_PATH
- Manager's existing susfs_add_sus_path() calls work
- Path hiding works as designed
```

## Verification

After rebuilding with this fix:

1. **Build Time**: No more attempts to inject non-existent functions
2. **Runtime**: Path hiding should work when you:
   - Add paths in KernelSU Manager's SUSFS settings
   - Paths become hidden from non-root processes
   - Processes can't see added paths in /proc, file listings, etc.

## Technical Details

### SUSFS API Functions That Actually Exist

```c
// From susfs.h - These are real:
void susfs_add_sus_path(void __user **user_info);
void susfs_add_sus_path_loop(void __user **user_info);
void susfs_set_priority_uid_filter(void __user **user_info);
void susfs_parse_priority_app_strings(void);

// These do NOT exist:
void susfs_parse_sus_path_app_strings(void);           // ❌ FAKE
void susfs_set_sus_path_uid_filter(void __user **);    // ❌ FAKE
```

### Code Structure

1. **Kernel side** (`susfs.c`):
   - Lines 225-421: Path hiding implementation
   - Guarded by `CONFIG_KSU_SUSFS_SUS_PATH`
   - Already handles everything needed

2. **Manager side** (`pkg_observer.c`):
   - Calls `susfs_add_sus_path()` via ioctl
   - No parsing initialization needed
   - Just works™

## References

- SUSFS Repository: https://gitlab.com/simonpunk/susfs4ksu
- Actual SUSFS Functions: `kernel_patches/include/linux/susfs.h`
- Path Implementation: `kernel_patches/fs/susfs.c` lines 225-421

## Migration Notes for Users

**If you've already built with the broken version:**

1. Pull the latest `OnePlus_KernelSU_SUSFS` repository
2. Force rebuild with `git pull` and re-run your build workflow
3. Flash the new kernel
4. Path hiding will now work correctly

**You do NOT need to:**
- Change any configuration files
- Modify any patches manually
- Update the KernelSU manager
- Do anything special - just rebuild!

---

**Last Updated**: 2026-12-28  
**Status**: ✅ Fixed in commit `60087e6`
