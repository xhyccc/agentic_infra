# ============================================================================
# Sensitive Data Handling Guide
# ============================================================================
# When working with Agentic AI Framework, certain files contain sensitive
# information (API keys, credentials, secrets) that must NEVER be
# committed to version control (Git).
# ============================================================================

## FILES TO NEVER COMMIT

### 1. Environment Files
These contain API keys, database credentials, and tokens:
- `.env` - Main environment configuration
- `.env.local` - Local override configuration
- `.env.*.local` - Environment-specific overrides

### 2. Secrets Configuration
Contains secrets for production/staging environments:
- `config/secrets.yml` - YAML secrets configuration
- `secrets.json` - JSON secrets file
- `credentials.json` - API and service credentials

### 3. API Keys and Tokens
Direct storage of sensitive authentication data:
- `api_key.txt` - Raw API keys
- `private_key.pem` - Private keys
- `tokens.json` - Auth tokens

## HOW TO MANAGE SENSITIVE FILES

### 1. Using .gitignore
The project includes a comprehensive `.gitignore` file that:
- Excludes all `.env*` files
- Excludes `secrets/` directories
- Excludes `credentials.json` files
- Excludes common secret file patterns

**VERIFY YOUR .GITIGNORE IS UP TO DATE:**

```bash
cat .gitignore | grep -E "(\.env|secrets|credentials)"
```

### 2. Creating Environment Template
Use `.env.example` as a template for required environment variables:
```bash
cp .env.example .env
# Then edit .env with your actual values
```

### 3. Checking for Committed Secrets
Before pushing to GitHub, check if any sensitive files were accidentally committed:

```bash
# Check if .env exists in git history
git log --all --full -- '*env*' | head -20

# Check for any committed secrets files
git ls-files | grep -E '(secrets|credentials|\.env|api_key)'

# If found, remove them from git history IMMEDIATELY:
git filter-branch --force --index-filter 'git rm --cached --ignore-unmatch <file>'
```

### 4. Using Environment Variables in Code
Instead of hardcoding secrets, use environment variables:

```python
import os
from dotenv import load_dotenv

load_dotenv()

# Use environment variables
api_key = os.getenv('API_KEY')
database_url = os.getenv('DATABASE_URL')
```

### 5. GitHub Repository Security

#### Enable Branch Protection
1. Go to repository Settings → Branches
2. Add protection rules for main/master branches
3. Require pull request reviews
4. Enable required status checks

#### Use GitHub Secrets for Actions
For CI/CD, use GitHub repository secrets instead of `.env`:
1. Go to repository Settings → Secrets and variables → Actions
2. Add secrets:
   - `ZHIPU_API_KEY`
   - `LLM_API_KEY`
   - `DATABASE_URL`
3. Reference in workflow:
   ```yaml
   env:
     ZHIPU_API_KEY: ${{ secrets.ZHIPU_API_KEY }}
   ```

## BEST PRACTICES

### DO:
- ✅ Use `.env` for local development
- ✅ Commit `.env.example` as template (not `.env`)
- ✅ Keep `.gitignore` up to date
- ✅ Review changes before committing (`git status`, `git diff`)
- ✅ Use GitHub Secrets for CI/CD workflows
- ✅ Rotate sensitive credentials regularly

### DON'T:
- ❌ Commit `.env` or `secrets.json` files
- ❌ Hardcode API keys in source code
- ❌ Push credentials to public repositories
- ❌ Ignore `.gitignore` patterns (they're there for your protection!)

## ACCIDENTAL EXPOSURE REMEDIATION

If you accidentally commit sensitive data:

### Option 1: Delete and Start Fresh (Recommended)
```bash
# Create new .gitignore
cat > .gitignore << 'EOF'
.env
.env.local
secrets/
credentials/
EOF

# Remove committed sensitive files
git rm --cached .env secrets.json

# Commit the removal
git commit -m "Remove sensitive files from history"

# Force push (careful - rewrites history)
git push origin main --force
```

### Option 2: BFG Repo-Cleaner (Advanced)
```bash
# Use BFG to remove large files or passwords from history
brew install bfg
bfg --delete-files .env --delete-files secrets.json .
git reflog --expire=now --all
git gc --prune=now --aggressive
```

## CURRENT SENSITIVE FILES IN THIS PROJECT

Based on the .gitignore configuration, ensure these files are excluded:

1. ✅ `.env` - Environment configuration (CURRENTLY EXISTS - CHECK!)
2. ✅ `.env.local` - Local overrides
3. ✅ `config/secrets.yml` - Production secrets
4. ✅ `credentials.json` - API credentials
5. ✅ All `.env.*.local` patterns
6. ✅ All `secrets/` directories

## VERIFICATION CHECKLIST

Before pushing to GitHub (account: xhyccc), verify:

- [ ] `.gitignore` includes all sensitive patterns
- [ ] No `.env` files in `git status`
- [ ] No `secrets/` or `credentials/` files tracked
- [ ] No API keys visible in source code
- [ ] `.env.example` exists (template for others)
- [ ] Branch protection enabled on GitHub
- [ ] GitHub Secrets configured for CI/CD

## CONTACT

If you suspect a credential has been compromised:
1. Immediately rotate the credential (change API key, reset password)
2. Check git history for accidental commits
3. Remove from all remote locations
4. Audit repository access (Settings → Collaborators)

## REFERENCE

- GitHub Security Guide: https://docs.github.com/en/code-security/getting-started/best-practices-for-secrets-management
- Git SCM Book: https://git-scm.com/book/en/v2/Git-Basics-Chapter-7#_gitignore
- OWASP Secrets Management: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html

---

**Remember: Once something is committed to Git, it's in history!**
**Even if you delete it from the current commit, it's still visible in previous commits.**
**Be extra careful with `.env` and secrets files.**

Generated: 2026-03-01
Version: 1.0
