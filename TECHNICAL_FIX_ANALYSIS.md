# Technical Fix: SUSFS Path Hiding Implementation

## Problem Analysis

### What Was Broken

The build action in `.github/actions/build-kernel/action.yml` (commit `b6231cb`) attempted to patch manager source code with calls to functions that don't exist:

```python
# Lines 1774, 1781 - Tried to inject this into pkg_observer.c:
"#ifdef CONFIG_KSU_SUSFS_SUS_PATH\n    susfs_parse_sus_path_app_strings();\n#endif\n"

# Lines 1792, 1799 - Tried to inject this into susfs.c (FinaSU only):
"case CMD_SUSFS_SET_SUS_PATH_UID_FILTER:\n        susfs_set_sus_path_uid_filter(arg);\n        return 0;\n"
```

### Why It Failed

SUSFS upstream source (`susfs4ksu` repository) contains:

```c
// EXIST IN SUSFS:
void susfs_add_sus_path(void __user **user_info);
void susfs_add_sus_path_loop(void __user **user_info);
void susfs_set_priority_uid_filter(void __user **user_info);
void susfs_parse_priority_app_strings(void);

// DO NOT EXIST IN SUSFS:
void susfs_parse_sus_path_app_strings(void);           // ❌ FAKE
void susfs_set_sus_path_uid_filter(void __user **);    // ❌ FAKE
```

The build action would:
1. Try to inject fake function calls
2. The injections would succeed (naive string replacement)
3. Resulting kernel would have broken references
4. Build/runtime failures or silently broken functionality

## How Path Hiding Actually Works

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     SUSFS Path Hiding Flow                   │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  1. Build Time: Kernel Compilation                           │
│     ├─ CONFIG_KSU_SUSFS_SUS_PATH=y enables:                  │
│     │  ├─ fs/open.c patches (intercept open())               │
│     │  ├─ fs/stat.c patches (intercept stat())               │
│     │  ├─ fs/proc/base.c patches (intercept /proc)           │
│     │  └─ Linux kernel built-in checks                       │
│     └─ No manager-side parsing needed                        │
│                                                               │
│  2. Runtime: Manager App Interaction                         │
│     ├─ User adds path in KernelSU Manager UI                 │
│     ├─ Manager calls: susfs_add_sus_path() ioctl             │
│     ├─ Kernel registers path in SUSFS data structure         │
│     └─ All future access to path is intercepted              │
│                                                               │
│  3. Access Control: When Process Accesses Path               │
│     ├─ Kernel intercepts at VFS layer                        │
│     ├─ Checks if process UID in allowed list                │
│     ├─ Checks if path in SUSFS hiding list                  │
│     ├─ If hidden: return ENOENT or EACCES                    │
│     └─ If allowed: proceed normally                          │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

### Code Locations

**SUSFS Kernel Implementation** (`susfs4ksu` repository):
- `kernel_patches/fs/susfs.c` lines 225-421: Path list management
- `kernel_patches/include/linux/susfs.h`: Public API (`susfs_add_sus_path`)
- No parsing function exists - path registration is done via ioctl

**Manager Usage** (KernelSU/pkg_observer.c):
- Already has `susfs_add_sus_path()` ioctl calls
- No new function injection needed
- Works as-is with kernel CONFIG enabled

## The Fix

**Commit**: `60087e6`

**Change**: Remove 48 lines of broken code, replace with 3 lines of documentation.

```bash
# BEFORE (broken):
-        if [ -f KernelSU/kernel/manager/pkg_observer.c ]; then
-          PY=python3
-          ...
-          # Try to inject susfs_parse_sus_path_app_strings()
-          # Try to inject CMD_SUSFS_SET_SUS_PATH_UID_FILTER
-          ...
-        fi

# AFTER (correct):
+        # NOTE: SUSFS path hiding (CONFIG_KSU_SUSFS_SUS_PATH) is enabled
+        # in kernel patches and works via susfs_add_sus_path() ioctl
+        # calls from manager - no manager-side parsing initialization
+        # is needed (susfs_parse_sus_path_app_strings does not exist)
+        echo "ℹ️  SUSFS path hiding: enabled via kernel CONFIG_KSU_SUSFS_SUS_PATH"
```

## Comparison: Path Hiding vs Priority Filter

Understanding the difference helps explain why the broken code was attempted:

### Priority UID Filter (Works with manager-side parsing)
```
Build:    CONFIG_KSU_SUSFS_PRIORITY_UID_FILTER=y
Kernel:   Patches + data structures ready
Manager:  Calls susfs_parse_priority_app_strings() to load UID list
Runtime:  Kernel checks against parsed UID list
Result:   ✅ Works - requires manager parsing
```

### Path Hiding (Works WITHOUT manager-side parsing)
```
Build:    CONFIG_KSU_SUSFS_SUS_PATH=y
Kernel:   Patches + data structures ready
Manager:  Calls susfs_add_sus_path() ioctl for each path
Runtime:  Kernel checks against registered paths
Result:   ✅ Works - does NOT need parsing function
```

The previous fix confused these two and tried to add path parsing like priority filter, which is architecturally wrong.

## Impact Analysis

### Before Fix
- Build Action: 48 lines of code trying to patch manager source
- Injection Logic: String replacement attempting to call fake functions
- Build Result: Injections might "succeed" (string found/replaced) but functions don't exist
- Runtime: Path hiding fails silently or causes errors
- Diagnosis: User confusion - "feature says enabled but doesn't work"

### After Fix  
- Build Action: 3 lines of documentation + echo message
- Injection Logic: None - removed entirely
- Build Result: Clean, no fake function calls injected
- Runtime: Path hiding works via kernel CONFIG + existing manager ioctls
- Diagnosis: Clear - path hiding works as designed

## Verification

### Build Time
```bash
# After pulling latest:
git log --oneline | head -1
# Should show: 60087e6 fix: Remove broken SUSFS path initialization code

# When building, should see:
# "ℹ️  SUSFS path hiding: enabled via kernel CONFIG_KSU_SUSFS_SUS_PATH"
# NOT "✅ SUSFS path UID filter integrated into manager" (old message)
```

### Runtime  
```bash
# Check kernel config:
zcat /proc/config.gz | grep CONFIG_KSU_SUSFS_SUS_PATH
# Output: CONFIG_KSU_SUSFS_SUS_PATH=y

# Verify SUSFS feature list:
cat /proc/ksu_features | grep -i path
# Should show features, not errors

# Test path hiding:
# (see SUSFS_PATH_HIDING_GUIDE.md for detailed testing)
```

## Why This Design (No Manager-Side Parsing)

SUSFS path hiding uses ioctl-based registration because:

1. **Dynamic Registration**: Paths can be added/removed at runtime without manager reload
2. **Scalability**: No pre-parsing overhead for large path lists
3. **Simplicity**: Manager just registers path strings, kernel handles the rest
4. **Consistency**: Same approach as other SUSFS features (susfs_add_sus_kstat, etc.)
5. **Performance**: Kernel-side data structure is optimized for fast lookups

By contrast, priority UID filter uses manager-side parsing because:
1. App name → UID resolution requires process lookup
2. UID filter must be atomic (one transaction for all UIDs)
3. Needs consistent UID bitmap across all features

## Lessons Learned

**For SUSFS Integration Developers**:

1. ✅ Always verify functions exist in target codebase before injecting references
2. ✅ Understand feature architecture before choosing implementation approach
3. ✅ Don't assume all SUSFS features work the same way
4. ✅ Document why each approach is used (parsing vs ioctl vs kernel-only)
5. ✅ Test injected code actually compiles and links

**For Reviewers**:

1. ✅ Catch suspicious new function calls in diff review
2. ✅ Verify functions exist in upstream sources
3. ✅ Question assumptions about feature architecture
4. ✅ Require test evidence for injected code

## References

- **SUSFS Source**: https://gitlab.com/simonpunk/susfs4ksu
- **API Header**: `kernel_patches/include/linux/susfs.h`
- **Path Implementation**: `kernel_patches/fs/susfs.c` (search `sus_path`)
- **Build Action**: `.github/actions/build-kernel/action.yml` (now fixed)

---

**Fix Commit**: `60087e6` (2026-12-28)  
**Problem Commit**: `b6231cb` (2026-11-30) - **REVERTED**  
**Repository**: https://github.com/LingLuo17/OnePlus_KernelSU_SUSFS
