import os
import sys
import subprocess
from pathlib import Path

REQUIRED_DIRS = [
    "frontend/public",
    "frontend/css",
    "frontend/js",
    "frontend/assets",
    "node_server/src/config",
    "node_server/src/middleware",
    "node_server/src/services",
    "node_server/src/routes",
    "node_server/tests",
    "python_backend/app/api/v1",
    "python_backend/app/authentication",
    "python_backend/app/authorization",
    "python_backend/app/agent",
    "python_backend/app/monitoring",
    "python_backend/app/decision_engine",
    "python_backend/app/memory",
    "python_backend/app/scheduling",
    "python_backend/app/resources",
    "python_backend/app/database",
    "python_backend/app/models",
    "python_backend/app/schemas",
    "python_backend/app/services",
    "python_backend/app/config",
    "python_backend/tests",
    "android_app/app/src/main/java/com/focusstudyagent/companion",
    "android_app/app/src/main/res/layout",
    "android_app/app/src/main/res/values",
    "android_app/tests",
    "docs",
    "scripts"
]

REQUIRED_FILES = [
    ".gitignore",
    ".env.example",
    "README.md"
]

def verify_structure(root_path: Path):
    print("==================================================")
    print("PHASE 1 VERIFICATION: MONOREPO STRUCTURE & PREREQUISITES")
    print("==================================================")
    
    passed = 0
    failed = 0
    
    print("\n1. Checking Required Directories...")
    for rel_dir in REQUIRED_DIRS:
        d = root_path / rel_dir
        if d.is_dir():
            print(f"  [PASS] Found directory: {rel_dir}")
            passed += 1
        else:
            print(f"  [FAIL] Missing directory: {rel_dir}")
            failed += 1
            
    print("\n2. Checking Required Files...")
    for rel_file in REQUIRED_FILES:
        f = root_path / rel_file
        if f.is_file() and f.stat().st_size > 0:
            print(f"  [PASS] Found non-empty file: {rel_file} ({f.stat().st_size} bytes)")
            passed += 1
        else:
            print(f"  [FAIL] Missing or empty file: {rel_file}")
            failed += 1
            
    print("\n3. Checking Execution Prerequisites...")
    # Check Python version
    py_version = sys.version_info
    if py_version.major == 3 and py_version.minor >= 12:
        print(f"  [PASS] Python version: {sys.version.split()[0]} (>= 3.12 required)")
        passed += 1
    else:
        print(f"  [FAIL] Python version: {sys.version.split()[0]} (Expected >= 3.12)")
        failed += 1
        
    # Check Node version
    try:
        node_res = subprocess.run(["node", "-v"], capture_output=True, text=True, check=True)
        print(f"  [PASS] Node version: {node_res.stdout.strip()}")
        passed += 1
    except Exception as e:
        print(f"  [FAIL] Node check error: {e}")
        failed += 1

    print("\n==================================================")
    print(f"SUMMARY: Passed: {passed}, Failed: {failed}")
    print("==================================================")
    if failed > 0:
        sys.exit(1)
    else:
        print("PHASE 1 VERIFICATION COMPLETE: ALL CHECKS PASSED.")

if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    verify_structure(base)
