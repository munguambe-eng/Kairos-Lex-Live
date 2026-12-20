# Deploying Kairos Lex to lex.kairos.co.mz

The website stays on Cloudflare Workers. Kairos Lex runs as a Docker container on a small Linux server (VPS), and Cloudflare puts it at `lex.kairos.co.mz`. The same server can later host Construction Intelligence (`construction.kairos.co.mz`) and Financial Crime Intelligence (`fci.kairos.co.mz`).

## 1. Put the code in a new private repository

Create a **new private** GitHub repository, for example `munguambe-eng/kairos-lex-demo`, and push this folder to it:

```bash
cd kairos-lex
git init -b main
git add .
git commit -m "Kairos Lex demo"
git remote add origin git@github.com:munguambe-eng/kairos-lex-demo.git
git push -u origin main
```

Do not reuse the old `kairos-lex` or `goaml_reporting` repositories; their history holds bank data and internal code.

## 2. Get a server

Any Ubuntu 24.04 VPS with **2 GB RAM** is enough (Hetzner CX22, DigitalOcean, Contabo, or a local Mozambican host). Note its public IP.

On the server:

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER   # log out and back in

git clone git@github.com:munguambe-eng/kairos-lex-demo.git
cd kairos-lex-demo
docker compose up -d --build
curl http://127.0.0.1:8000/api/health    # {"ok":true}
```

The container listens on `127.0.0.1:8000` only, so nothing reaches it except the reverse proxy below.

## 3. Add HTTPS with Caddy

```bash
sudo apt install -y caddy
```

Edit `/etc/caddy/Caddyfile`:

```
lex.kairos.co.mz {
    reverse_proxy 127.0.0.1:8000
}

# Later:
# construction.kairos.co.mz { reverse_proxy 127.0.0.1:8100 }
# fci.kairos.co.mz          { reverse_proxy 127.0.0.1:8200 }
```

```bash
sudo systemctl reload caddy
sudo ufw allow 22,80,443/tcp && sudo ufw enable
```

## 4. Point the subdomain at the server (Cloudflare)

Cloudflare dashboard → **kairos.co.mz** → **DNS** → **Add record**:

| Type | Name | Content | Proxy |
|---|---|---|---|
| A | `lex` | your server IP | Proxied (orange cloud) |

Then **SSL/TLS** → **Overview** → set the mode to **Full (strict)**. Caddy has its own certificate, so this works straight away.

The website, email (`mail`, MX) and `webmail` records are not affected.

## 5. Decide who can open it

**Option A, private (recommended while you share it with prospects one by one).** Cloudflare **Zero Trust** → **Access** → **Applications** → **Add an application** → **Self-hosted**:

- Domain: `lex.kairos.co.mz`
- Policy: **Allow**, include **Emails** you list (prospects), or **Emails ending in** `@kairos.co.mz`
- Login method: **One-time PIN** (people get a code by email; no accounts needed)

The free plan covers up to 50 users.

**Option B, public demo.** Skip Access. Everything shown is synthetic, so this is safe, but anyone can see it.

## 6. Link it from the website

On the Kairos Lex product page of kairos.co.mz, add a "See the live demo" link to `https://lex.kairos.co.mz`.

## Updating

```bash
cd kairos-lex-demo
git pull
docker compose up -d --build
```

## Without a server

Railway or Render can build the `Dockerfile` directly from the GitHub repository (port 8000). Add `lex.kairos.co.mz` as a custom domain there and create the CNAME record they show you in Cloudflare. It costs a little more each month than a VPS, but there is no server to maintain.
