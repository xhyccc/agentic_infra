# Quick Setup Guide

## 🚀 Getting Started with Agentic AI Framework

### Prerequisites

1. **Python 3.8+** required
   ```bash
   python --version  # Should be 3.8 or higher
   ```

2. **Install dependencies**
   ```bash
   ./build.sh  # Or: pip install -e .
   ```

3. **Run tests to verify setup**
   ```bash
   ./test_all.sh  # Runs all 40 tests
   ```

---

## 🔐 Secure Configuration Setup

### Step 1: Copy Environment Template

```bash
# Copy the example environment file to create your local .env
cp .env.example .env
```

### Step 2: Add Your Credentials

Edit `.env` and fill in your API keys:

```bash
# Open with your preferred editor
nano .env        # or
vim .env         # or
code .env        # VS Code
```

**Required:**
- `ZHIPU_API_KEY` - Get from [BigModel API](https://open.bigmodel.cn/dev/api#lm)
- At least one LLM provider API key (OpenAI, Anthropic, etc.)

**Optional:**
- `OPENAI_API_KEY` - If using OpenAI
- `ANTHROPIC_API_KEY` - If using Anthropic
- `SILICONFLOW_API_KEY` - If using SiliconFlow
- `REDPANDA_BOOTSTRAP_SERVERS` - If using real Redpanda
- `DYNAMODB_*` - If using real DynamoDB

### Step 3: Verify .gitignore Protects You

```bash
# Check that .env is ignored
cat .gitignore | grep "\.env"

# Should see: .env
# If not, add it to .gitignore
echo ".env" >> .gitignore
```

**IMPORTANT:** `.env` is already in `.gitignore` so it won't be committed to GitHub. ✅

---

## 📝 Usage Examples

### Run All Tests

```bash
./test_all.sh
# Output: 40 tests pass (14 unit, 6 integration, 19 infrastructure, 1 benchmark)
```

### Run Specific Test Category

```bash
python -m pytest tests/unit/ -v              # Unit tests only
python -m pytest tests/integration/ -v         # Integration tests only
python -m pytest tests/infrastructure/ -v    # Infrastructure tests only
python -m pytest tests/benchmarks/ -v         # Benchmark tests only
```

### Clean and Rebuild

```bash
./clean_and_build.sh
# Output: Removes all caches and reinstalls dependencies
```

---

## 🔒️ Security Best Practices

### DO ✅

- [ ] Use `.env.example` as template (commit to Git)
- [ ] Keep `.env` in `.gitignore` (already done!)
- [ ] Use environment variables in code, not hardcoded secrets
- [ ] Rotate API keys regularly
- [ ] Use different keys for dev/staging/production
- [ ] Review `SECURITY.md` for detailed security guide

### DON'T ❌

- [ ] Commit `.env` file to Git
- [ ] Push secrets to public repositories
- [ ] Share `.env` file with team via email/chat
- [ ] Hardcode API keys in Python files
- [ ] Ignore `.gitignore` patterns (they protect you!)

---

## 🧪 Testing Your Setup

After configuration, verify everything works:

```bash
# 1. Run clean build
./clean_and_build.sh

# 2. Run all tests
./test_all.sh

# 3. Check test results
# Should see: "✓✓✓ ALL TESTS PASSED!"
```

---

## 📚 Additional Resources

- **Full Security Guide:** See [SECURITY.md](SECURITY.md) for comprehensive security practices
- **Architecture Documentation:** See [README.md](README.md) for system overview
- **API Documentation:** See `docs/api/` for API reference

---

## ❓ Troubleshooting

### "Module not found" errors

```bash
# Solution: Reinstall dependencies
pip uninstall -y $(basename $(pwd))
pip install -e .
```

### "Permission denied" errors

```bash
# Solution: Make scripts executable
chmod +x *.sh
```

### "No module named 'X'" errors

```bash
# Solution: Check Python version and virtual environment
python --version  # Should be 3.8+
which python       # Should point to correct environment
```

---

## 📞 Support

For issues or questions:
1. Check [SECURITY.md](SECURITY.md) first
2. Review `.gitignore` to ensure sensitive files are excluded
3. Check this guide for common issues
4. Review error messages from test output

---

**Remember:** Your `.env` file contains real API keys and secrets. Keep it private! 🔐

Generated: 2026-03-01
