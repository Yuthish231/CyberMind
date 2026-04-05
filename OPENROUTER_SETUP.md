# OpenRouter Free API Integration Guide

## Overview
CyberMind now uses **OpenRouter's FREE tier** for Minimax M2.5 model as a fast fallback when Ollama times out.

### LLM Priority Chain
```
🟢 Ollama (local, completely FREE - ~30-60s timeout)
    ↓ if timeout/unavailable
🟡 OpenRouter (free Minimax M2.5 - 45s timeout, NO key needed!)
    ↓ if no internet
🟠 HuggingFace FLAN-T5 (local, FREE but slower - no timeout)
    ↓ if HF not available
⚫ Extractive (keyword-based fallback - always works)
```

## Why OpenRouter?

**Advantages over Blackbox:**
- ✅ **Truly FREE** - No API key required at all (free tier available)
- ✅ **Better model** - Minimax M2.5 is faster and more reliable than previous fallback
- ✅ **Optional rate limit increase** - Add API key only if you hit rate limits
- ✅ **Standard API** - OpenAI-compatible chat completion format
- ✅ **Transparent** - Clear free tier pricing and limits
- ✅ **Reliable** - Used by thousands of projects

**vs. Ollama:**
- Ollama: Local only, sometimes times out, slower for complex tasks
- OpenRouter: Cloud-based, consistent response times, better quality

**vs. HuggingFace:**
- HuggingFace: 20-60 seconds per query, CPU only
- OpenRouter: 5-15 seconds per query, GPU-accelerated

## Getting Started

### ✅ Works Out-of-the-Box (No Setup!)
CyberMind uses OpenRouter free tier by default. **No API key needed.**

Just run:
```bash
python app.py
```

Check logs for:
- `🟢 Using Ollama` - If Ollama responds quickly ✅
- `🟡 Using OpenRouter` - If Ollama times out ✅

### Optional: Set API Key for Higher Rate Limits

**Step 1: Get a FREE OpenRouter API Key**
- Visit [openrouter.ai](https://openrouter.ai)
- Click "Profile" or "Settings" 
- Copy your API key (free tier available, no payment required)
- Optional: Set monthly usage budget to prevent unexpected charges

**Step 2: Set Environment Variable**
```bash
# Windows (PowerShell)
$env:OPENROUTER_API_KEY = "sk-or-v1-your-key-here"

# Windows (Command Prompt)
set OPENROUTER_API_KEY=sk-or-v1-your-key-here

# Linux/Mac
export OPENROUTER_API_KEY="sk-or-v1-your-key-here"
```

**Step 3: Restart CyberMind**
- App will detect the key automatically
- Check logs - no visible change, but rate limits increase

## How It Works

### Without API Key (Free Tier - Default)
```
POST https://openrouter.ai/api/v1/chat/completions
Headers:
  - Content-Type: application/json
  - HTTP-Referer: https://github.com/cybermind-threat-intel
  - X-Title: CyberMind
Model: minimax/minimax-m2.5
Response Time: ~5-15 seconds
Rate Limit: Generous free tier (check openrouter.ai for current limits)
```

### With API Key (Authenticated)
```
Same as above, plus:
  - Authorization: Bearer sk-or-v1-xxxxx
Benefits:
  - Higher rate limits
  - Quota tracking in dashboard
  - Faster processing (prioritized queue)
```

## Configuration Example (.env file - optional)

Create a `.env` file in the cybermind directory:
```env
# Optional: OpenRouter API key (leave empty for free tier)
OPENROUTER_API_KEY=sk-or-v1-your-key-here

# Other settings stays same:
# OLLAMA_URL=http://localhost:11434
# OLLAMA_MODEL=mistral
```

Load with:
```bash
# In your app startup or use python-dotenv
from dotenv import load_dotenv
load_dotenv()
```

## Performance Expectations

### Response Times (end-to-end, including network)
- **Ollama** (local): 30-60 seconds (or timeout and fallback)
- **OpenRouter** (cloud): 5-15 seconds ⚡ **Faster!**
- **HuggingFace** (local): 20-60 seconds
- **Extractive** (keyword): <1 second

### Quality (subjective, from worst to best)
1. ⚫ Extractive - Good for IOC/keyword extraction, weak for analysis
2. 🟠 HuggingFace - Decent for summaries, weak for complex reasoning
3. 🟢 Ollama - Good quality, sometimes slow or times out
4. 🟡 **OpenRouter - Best quality + speed balance** ⭐

## Cost Analysis

### Monthly Cost (typical usage)
- **Ollama**: $0 (runs on your machine, electricity only)
- **OpenRouter free tier**: $0 (1M tokens/month free)
- **OpenRouter paid**: $0.01-$0.15 per 1M tokens (optional)
- **HuggingFace**: $0 (local)

### Recommendation
- **Default**: Use Ollama + OpenRouter free tier (completely FREE)
- **If hitting limits**: Get API key (still no payment for many use cases)
- **Never needed**: Pay for other LLMs

## Troubleshooting

### OpenRouter not being used
**Check if Ollama is running:**
```bash
curl http://localhost:11434/api/tags
```
If you get a response, Ollama is winning the priority race (which is fine).

**Check internet connection:**
```bash
ping openrouter.ai
```
If no response, fallback to HuggingFace.

### Getting "API Error 429: Rate Limited"
- **Free tier limit reached** - Get API key to increase limits
- **Key is invalid** - Check OPENROUTER_API_KEY env var
- **Too many simultaneous requests** - Wait and retry

### Getting timeout errors
- Check your internet speed (OpenRouter needs ~100ms latency)
- Try setting API key for prioritized queue
- Fall back works automatically to HuggingFace

### Getting "Could not parse API response"
- OpenRouter API might be having issues (rare)
- Check [OpenRouter status](https://status.openrouter.ai)
- Falls back automatically

## Free Tier Limits

OpenRouter free tier (no API key):
- Purpose: Test and light usage
- Limits: ~1M tokens/month (varies)
- Speed: Standard queue

With API key:
- Purpose: Production usage
- Limits: Based on payment method (set budget limit)
- Speed: Prioritized queue
- Cost: Pay-as-you-go (optional)

Check live limits:
```
https://openrouter.ai/info/models/minimax/minimax-m2.5
```

## Security Notes

- **Free tier**: No authentication needed, safe to use without key ✅
- **API key**: Treat like a password, don't commit to git
  - Add to `.env` and `.gitignore`
  - Never hardcode in source files
  - Rotate if leaked
- **Data privacy**: OpenRouter doesn't train on your data (check their privacy policy)
- **Ollama**: All local, completely private ✅

## Model Details: Minimax M2.5

**Provider**: OpenRouter (routes to Minimax's endpoints)
**Model**: minimax/minimax-m2.5
**Class**: Large language model (open-source based, fine-tuned)
**Input**: Text
**Output**: Text
**Context window**: 32K tokens (~25,000 words)
**Training data**: Up to April 2024
**Cost**: FREE on OpenRouter tier

## Comparison Table

| Aspect | Ollama | OpenRouter | HuggingFace | Extractive |
|--------|--------|-----------|------------|-----------|
| **Cost** | $0 | $0 | $0 | $0 |
| **Speed** | 30-60s | 5-15s | 20-60s | <1s |
| **Quality** | Good | Excellent | Fair | Poor |
| **Offline** | Yes | No | Yes | Yes |
| **Setup** | Install Ollama | None | Install HF | Built-in |
| **API Key** | No | Optional | No | No |
| **When Used** | 1st | 2nd* | 3rd | 4th |

*When Ollama unavailable or slow

## API Response Example

```python
# Request
POST https://openrouter.ai/api/v1/chat/completions
{
    "model": "minimax/minimax-m2.5",
    "messages": [
        {"role": "user", "content": "What is APT28?"}
    ],
    "temperature": 0.2
}

# Response
{
    "id": "gen-xxx",
    "object": "text_completion",
    "created": 1234567890,
    "model": "minimax/minimax-m2.5",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "APT28 is a Russian state-sponsored group..."
            },
            "finish_reason": "stop"
        }
    ],
    "usage": {
        "prompt_tokens": 15,
        "completion_tokens": 125,
        "total_tokens": 140
    }
}
```

## Fallback Chain in Action

**Example 1: Ollama works**
```
User query → Ollama responds in 15s ✅
Result: Uses Ollama (local, private)
```

**Example 2: Ollama times out, OpenRouter available**
```
User query → Ollama timeout (30s) → Tries OpenRouter → Responds in 8s ✅
Result: Uses OpenRouter (cloud, fast)
```

**Example 3: Ollama times out, no internet**
```
User query → Ollama timeout (30s) → OpenRouter fails → HuggingFace → Responds in 40s ✅
Result: Uses HuggingFace (local, slow)
```

**Example 4: All LLMs fail**
```
User query → All LLMs fail → Extractive keyword → Responds in <1s ✅
Result: Uses keyword extraction (always works)
```

## Future Improvements

Potential enhancements:
- [ ] Cache frequently asked questions (reduce API calls)
- [ ] Streaming responses from OpenRouter
- [ ] Cost tracking dashboard
- [ ] Support for other OpenRouter models (Claude, GPT-4, etc.)
- [ ] Batch processing for bulk analysis

## Support & Resources

**OpenRouter:**
- Website: https://openrouter.ai
- Docs: https://openrouter.ai/docs
- Status: https://status.openrouter.ai
- Models: https://openrouter.ai/info

**CyberMind:**
- GitHub: https://github.com/cybermind-threat-intel
- Issues: Report bugs here
- FAQ: See README.md

## FAQ

**Q: Is OpenRouter free?**
A: Yes, free tier available with NO payment needed. API key optional.

**Q: Will OpenRouter access my threat data?**
A: OpenRouter doesn't train on your API calls. Check their privacy policy.

**Q: Can I use CyberMind offline?**
A: Yes! Ollama works fully offline. OpenRouter is only fallback.

**Q: What if OpenRouter goes down?**
A: Falls back to HuggingFace (local, slower). Always have a fallback chain.

**Q: How do I switch back to only Ollama?**
A: Just don't set OPENROUTER_API_KEY. Ollama is priority 1.

**Q: Can I use other OpenRouter models?**
A: Yes, modify the `model` field in code (minimax/minimax-m2.5 → your-model-id)

**Q: Is there a limit to free tier?**
A: Yes (~1M tokens/month), but typically enough for testing. Get API key for more.

**Q: How do I set a budget cap?**
A: In OpenRouter dashboard → Settings → Billing → Set usage limit
