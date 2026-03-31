# Ollama Setup Guide for PersonaDock

This guide explains how to install, configure and run Ollama so that PersonaDock can connect to it properly — on macOS, Windows, and Linux.

---

## 1. Install Ollama

Download and install from **https://ollama.ai**

| Platform | Method |
|---|---|
| macOS | Download the `.dmg` installer |
| Windows | Download the `.exe` installer |
| Linux | `curl -fsSL https://ollama.ai/install.sh \| sh` |

---

## 2. Download a Model

Once Ollama is installed, open a terminal and pull a model:

```bash
ollama pull llama3        # Recommended — fast and capable
ollama pull mistral       # Good alternative
ollama pull llava         # For vision support (image upload)
```

List your installed models:
```bash
ollama list
```

---

## 3. Start Ollama

### macOS / Linux
```bash
ollama serve
```

### Windows
Ollama starts automatically as a background service after installation.
You can also launch it manually from the Start menu or run:
```powershell
ollama serve
```

### Verify it's running
```bash
curl http://localhost:11434/api/tags
```
You should see a JSON response listing your models.

---

## 4. Allow Network Access (optional)

By default Ollama only listens on `127.0.0.1` (localhost).
If you want to run Ollama on one machine and PersonaDock on another (e.g. a local network setup), you need to bind Ollama to all interfaces.

### macOS — permanent

```bash
launchctl setenv OLLAMA_HOST "0.0.0.0"
```

Then restart your Mac. Ollama will now accept connections from other devices on the network.

### Windows — permanent (PowerShell as Administrator)

```powershell
[Environment]::SetEnvironmentVariable("OLLAMA_HOST", "0.0.0.0", "User")
```

Or via the GUI:
1. Search **"Environment Variables"** in the Start menu
2. Click **"Edit the system environment variables"**
3. Under **User variables**, click **New**
4. Name: `OLLAMA_HOST` / Value: `0.0.0.0`
5. Click OK and **restart Ollama**

### Linux (systemd)

```bash
sudo systemctl edit ollama
```

Add under `[Service]`:
```
Environment="OLLAMA_HOST=0.0.0.0"
```

Then:
```bash
sudo systemctl restart ollama
```

### Temporary (any platform)

```bash
OLLAMA_HOST="0.0.0.0" ollama serve
```

---

## 5. Configure PersonaDock to Use a Remote Ollama

Once Ollama is accessible on the network, tell PersonaDock where to find it.

Copy `.env.example` to `.env` at the project root:

```bash
cp .env.example .env
```

Edit `.env`:
```env
OLLAMA_ENDPOINT=http://192.168.1.x:11434
```

Replace `192.168.1.x` with the IP address of the machine running Ollama.
PersonaDock will use this endpoint automatically on next launch.

---

## 6. CORS Configuration (advanced)

PersonaDock communicates with Ollama from Python (server-side), so CORS is not required for normal use.

However, if you are building additional web tooling on top of PersonaDock or extending it with browser-based features, you may need to set:

### macOS — permanent
```bash
launchctl setenv OLLAMA_ORIGINS "*"
```
Restart your Mac.

### Windows — permanent (PowerShell as Administrator)
```powershell
[Environment]::SetEnvironmentVariable("OLLAMA_ORIGINS", "*", "User")
```
Restart Ollama.

### Linux (systemd)
```bash
sudo systemctl edit ollama
```
Add:
```
Environment="OLLAMA_ORIGINS=*"
```
Then: `sudo systemctl restart ollama`

### Temporary (any platform)
```bash
OLLAMA_ORIGINS="*" ollama serve
```

---

## 7. Recommended Models

| Model | Size | Use case |
|---|---|---|
| `llama3:8b` | ~5 GB | General roleplay, fast |
| `llama3:70b` | ~40 GB | Best quality, needs GPU |
| `mistral:7b` | ~4 GB | Good balance quality/speed |
| `llava:7b` | ~5 GB | Vision support (image upload) |
| `lfm2.5-thinking` | varies | Reasoning-heavy personas (NEXUS-7) |

---

## 8. Troubleshooting

### "Cannot reach Ollama" in PersonaDock
- Check Ollama is running: `curl http://localhost:11434/api/tags`
- If using a remote machine, verify `OLLAMA_HOST=0.0.0.0` is set and firewall allows port `11434`
- Check the endpoint in your `.env` file matches the Ollama machine's IP

### "No models found"
```bash
ollama list           # Check what's installed
ollama pull llama3    # Download a model
```

### Ollama crashes or won't start
```bash
ollama logs           # View error logs
```

### Performance is slow
- Use a quantized model (e.g. `llama3:8b-q4_0`) for faster inference
- Make sure Ollama is using your GPU: check `ollama ps` during generation
- On Mac: Apple Silicon (M1/M2/M3) runs Ollama very efficiently via Metal
- On Windows: install the CUDA version of Ollama for Nvidia GPU acceleration

---

For more information: **https://github.com/ollama/ollama/blob/main/docs/faq.md**
