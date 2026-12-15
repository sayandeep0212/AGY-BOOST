# Optional pre-commit hook

Create `.git/hooks/pre-commit` (make it executable with `chmod +x`):

```sh
#!/bin/sh
python3 /ABSOLUTE/PATH/TO/skills/secret-guard/scripts/scan_secrets.py --staged || {
  echo "Commit blocked by secret-guard. Fix or bypass once with: git commit --no-verify"
  exit 1
}
```

On Windows with Git for Windows, use `python` instead of `python3`. If you move the skills folder, update the path.
