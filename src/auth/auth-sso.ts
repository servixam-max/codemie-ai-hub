/**
 * OpenCode SSO Authentication Module
 * Implements PKCE-based OAuth2 flow with Codemie
 */

import crypto from 'crypto';
import http from 'http';
import { URL } from 'url';
import { exec } from 'child_process';
import { promisify } from 'util';

const execAsync = promisify(exec);

export interface AuthConfig {
  codemieInstanceUrl?: string;
  codemieAuthUrl: string;
  codemieTokenUrl: string;
  clientId: string;
  clientSecret?: string;
  redirectUri?: string;
  port?: number;
  scopes: string[];
}

export interface AuthToken {
  accessToken: string;
  refreshToken?: string;
  expiresIn: number;
  tokenType: string;
  issuedAt: number;
  userEmail?: string;
  userName?: string;
}

export interface SSOState {
  status: 'idle' | 'starting' | 'waiting_browser' | 'code_received' | 'exchanging' | 'success' | 'error';
  message: string;
  authUrl?: string;
  error?: string;
  token?: AuthToken;
}

export class CodemieSSOAuthenticator {
  private config: AuthConfig;
  private localServer: http.Server | null = null;
  private authorizationCode: string | null = null;
  private authError: string | null = null;
  private stateListener: ((state: SSOState) => void) | null = null;
  private currentState: SSOState = { status: 'idle', message: 'Inactivo' };

  private directToken: AuthToken | null = null;

  constructor(config: AuthConfig) {
    this.config = config;
  }

  onStateChange(listener: (state: SSOState) => void): void {
    this.stateListener = listener;
  }

  private updateState(newState: Partial<SSOState>): void {
    this.currentState = { ...this.currentState, ...newState };
    if (this.stateListener) {
      this.stateListener(this.currentState);
    }
  }

  getState(): SSOState {
    return this.currentState;
  }

  static buildEndpointsFromInstanceUrl(instanceUrl: string): { authUrl: string; tokenUrl: string } {
    let cleanUrl = instanceUrl.trim();
    if (cleanUrl.endsWith('/')) {
      cleanUrl = cleanUrl.slice(0, -1);
    }
    if (!cleanUrl.startsWith('http://') && !cleanUrl.startsWith('https://')) {
      cleanUrl = `https://${cleanUrl}`;
    }

    if (cleanUrl.includes('epam.com') || cleanUrl.includes('code-assistant-api')) {
      const base = cleanUrl.includes('code-assistant-api') ? cleanUrl : `${cleanUrl}/code-assistant-api`;
      return {
        authUrl: `${base}/v1/auth/login`,
        tokenUrl: `${base}/v1/auth/token`,
      };
    }

    return {
      authUrl: `${cleanUrl}/oauth/authorize`,
      tokenUrl: `${cleanUrl}/oauth/token`,
    };
  }

  private generatePKCE(): { verifier: string; challenge: string } {
    const verifier = crypto
      .randomBytes(32)
      .toString('base64url')
      .slice(0, 128);

    const challenge = crypto
      .createHash('sha256')
      .update(verifier)
      .digest('base64url');

    return { verifier, challenge };
  }

  private async startCallbackServer(preferredPort?: number): Promise<number> {
    return new Promise((resolve, reject) => {
      this.localServer = http.createServer((req, res) => {
        const port = (this.localServer?.address() as any)?.port || 8080;
        const url = new URL(req.url || '/', `http://localhost:${port}`);

        // 1. Direct token from CodeMie SSO (base64 JSON containing cookies.codemie_access_token)
        let tokenRaw = url.searchParams.get('token') || url.searchParams.get('auth') || url.searchParams.get('data');
        if (!tokenRaw && url.search) {
          const decoded = decodeURIComponent(url.search);
          const match = /(?:^|[?&])token=([^&]+)/.exec(decoded);
          if (match && match[1]) tokenRaw = match[1];
        }

        if (tokenRaw) {
          try {
            const tokenObj = JSON.parse(Buffer.from(tokenRaw, 'base64').toString('utf-8'));
            const accessToken = tokenObj?.cookies?.codemie_access_token || tokenObj?.accessToken || tokenObj?.token;
            if (accessToken) {
              const authToken: AuthToken = {
                accessToken,
                refreshToken: tokenObj?.refreshToken,
                expiresIn: 86400 * 30,
                tokenType: 'Bearer',
                issuedAt: Date.now(),
              };

              try {
                const parts = accessToken.split('.');
                if (parts.length === 3) {
                  const payload = JSON.parse(Buffer.from(parts[1], 'base64url').toString('utf-8'));
                  authToken.userEmail = payload.email || payload.upn || payload.preferred_username || payload.sub;
                  authToken.userName = payload.name || payload.given_name;
                  if (payload.exp && typeof payload.exp === 'number') {
                    authToken.expiresIn = Math.max(3600, payload.exp - Math.floor(Date.now() / 1000));
                  }
                }
              } catch {}

              this.directToken = authToken;
              this.updateState({
                status: 'success',
                message: '¡Autenticación completada con éxito!',
                token: authToken,
              });

              res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
              res.end(`
                <!DOCTYPE html>
                <html lang="es">
                <head>
                  <meta charset="utf-8">
                  <title>Autenticado - OpenCode & CodeMie</title>
                  <style>
                    body { font-family: system-ui, sans-serif; background: #0b0f19; color: #f8fafc; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }
                    .box { background: #1e293b; padding: 2.5rem; border-radius: 1rem; border: 1px solid #10b981; max-width: 480px; text-align: center; box-shadow: 0 10px 25px rgba(0,0,0,0.5); }
                    h1 { color: #34d399; margin-top: 0; }
                    p { color: #94a3b8; line-height: 1.5; }
                    .badge { display: inline-block; background: rgba(52,211,153,0.15); color: #34d399; padding: 0.25rem 0.75rem; border-radius: 9999px; font-weight: 600; font-size: 0.875rem; margin-bottom: 1rem; }
                  </style>
                </head>
                <body>
                  <div class="box">
                    <span class="badge">OpenCode + CodeMie</span>
                    <h1>✅ ¡Autenticación Exitosa!</h1>
                    <p>Tu cuenta corporativa de <strong>CodeMie</strong> ha sido conectada correctamente.</p>
                    <p>Esta ventana se cerrará automáticamente en unos segundos.</p>
                  </div>
                  <script>
                    setTimeout(() => { window.close(); }, 2500);
                  </script>
                </body>
                </html>
              `);

              setTimeout(() => {
                this.closeCallbackServer();
              }, 1200);
              return;
            }
          } catch (e: any) {
            console.error('Error al decodificar token SSO:', e);
          }
        }

        const code = url.searchParams.get('code');
        const error = url.searchParams.get('error');

        if (error) {
          const errorDesc = url.searchParams.get('error_description') || error;
          this.authError = `${error}: ${errorDesc}`;
          this.updateState({
            status: 'error',
            error: this.authError,
            message: `Error de autenticación: ${errorDesc}`,
          });

          res.writeHead(400, { 'Content-Type': 'text/html; charset=utf-8' });
          res.end(`
            <!DOCTYPE html>
            <html lang="es">
            <head>
              <meta charset="utf-8">
              <title>Error de Autenticación - OpenCode</title>
              <style>
                body { font-family: system-ui, sans-serif; background: #0b0f19; color: #f87171; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }
                .box { background: #1e293b; padding: 2.5rem; border-radius: 1rem; border: 1px solid #ef4444; max-width: 480px; text-align: center; }
                h1 { color: #f87171; margin-top: 0; }
                p { color: #94a3b8; }
              </style>
            </head>
            <body>
              <div class="box">
                <h1>❌ Autenticación Fallida</h1>
                <p>${this.authError}</p>
                <p>Puedes cerrar esta ventana y regresar al panel de OpenCode.</p>
              </div>
            </body>
            </html>
          `);
        } else if (code) {
          this.authorizationCode = code;
          this.updateState({
            status: 'code_received',
            message: 'Código de autorización recibido. Canjeando token...',
          });

          res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
          res.end(`
            <!DOCTYPE html>
            <html lang="es">
            <head>
              <meta charset="utf-8">
              <title>Autenticado - OpenCode & CodeMie</title>
              <style>
                body { font-family: system-ui, sans-serif; background: #0b0f19; color: #f8fafc; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }
                .box { background: #1e293b; padding: 2.5rem; border-radius: 1rem; border: 1px solid #10b981; max-width: 480px; text-align: center; box-shadow: 0 10px 25px rgba(0,0,0,0.5); }
                h1 { color: #34d399; margin-top: 0; }
                p { color: #94a3b8; line-height: 1.5; }
                .badge { display: inline-block; background: rgba(52,211,153,0.15); color: #34d399; padding: 0.25rem 0.75rem; border-radius: 9999px; font-weight: 600; font-size: 0.875rem; margin-bottom: 1rem; }
              </style>
            </head>
            <body>
              <div class="box">
                <span class="badge">OpenCode + CodeMie</span>
                <h1>✅ ¡Autenticación Exitosa!</h1>
                <p>Tu cuenta de <strong>CodeMie</strong> ha sido conectada correctamente con OpenCode.</p>
                <p>Puedes cerrar esta pestaña y volver a la aplicación.</p>
              </div>
              <script>
                setTimeout(() => { window.close(); }, 3000);
              </script>
            </body>
            </html>
          `);
        } else {
          res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' });
          res.end('Petición no reconocida.');
        }

        setTimeout(() => {
          this.closeCallbackServer();
        }, 1500);
      });

      const tryPort = preferredPort || 8080;
      this.localServer.listen(tryPort, 'localhost', () => {
        const port = (this.localServer?.address() as any)?.port;
        resolve(port);
      });

      this.localServer.on('error', (err: any) => {
        if (err.code === 'EADDRINUSE' && tryPort !== 0) {
          // If preferred port is in use, retry with any available port
          this.localServer?.close();
          this.localServer = null;
          this.startCallbackServer(0).then(resolve).catch(reject);
        } else {
          reject(err);
        }
      });
    });
  }

  private closeCallbackServer(): void {
    if (this.localServer) {
      try {
        this.localServer.close();
      } catch {}
      this.localServer = null;
    }
  }

  async openBrowser(url: string): Promise<void> {
    const command = process.platform === 'win32'
      ? `start "" "${url}"`
      : process.platform === 'darwin'
      ? `open "${url}"`
      : `xdg-open "${url}"`;

    try {
      await execAsync(command);
    } catch (error) {
      console.error('Failed to open browser automatically:', error);
      console.log(`Please open this URL manually in your browser:\n${url}\n`);
    }
  }

  private async exchangeCodeForToken(
    code: string,
    verifier: string,
    redirectUri: string
  ): Promise<AuthToken> {
    this.updateState({ status: 'exchanging', message: 'Intercambiando código por token...' });

    const params = new URLSearchParams({
      grant_type: 'authorization_code',
      code,
      client_id: this.config.clientId,
      redirect_uri: redirectUri,
      code_verifier: verifier,
    });

    if (this.config.clientSecret) {
      params.append('client_secret', this.config.clientSecret);
    }

    const response = await fetch(this.config.codemieTokenUrl, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        'Accept': 'application/json',
      },
      body: params.toString(),
    });

    if (!response.ok) {
      const errorText = await response.text();
      let errorMsg = `HTTP ${response.status}: ${response.statusText}`;
      try {
        const errorJson = JSON.parse(errorText);
        errorMsg = errorJson.error_description || errorJson.error || errorMsg;
      } catch {}
      throw new Error(`Error en intercambio de token: ${errorMsg}`);
    }

    const data = await response.json() as any;

    const token: AuthToken = {
      accessToken: data.access_token,
      refreshToken: data.refresh_token,
      expiresIn: data.expires_in || 3600,
      tokenType: data.token_type || 'Bearer',
      issuedAt: Date.now(),
    };

    // Decode claims if JWT
    try {
      const parts = token.accessToken.split('.');
      if (parts.length === 3) {
        const payload = JSON.parse(Buffer.from(parts[1], 'base64url').toString('utf-8'));
        token.userEmail = payload.email || payload.upn || payload.preferred_username;
        token.userName = payload.name || payload.given_name;
      }
    } catch {}

    this.updateState({
      status: 'success',
      message: '¡Autenticación completada con éxito!',
      token,
    });

    return token;
  }

  async authenticate(customPort?: number): Promise<AuthToken> {
    this.updateState({ status: 'starting', message: 'Iniciando servidor de autenticación local...' });

    this.directToken = null;
    this.authorizationCode = null;
    this.authError = null;

    const { verifier, challenge } = this.generatePKCE();
    const state = crypto.randomBytes(16).toString('hex');
    const port = await this.startCallbackServer(customPort || this.config.port || 8080);

    const redirectUri = `http://localhost:${port}/callback`;

    let authUrlString = '';
    const rawAuth = this.config.codemieAuthUrl || '';

    if (rawAuth.includes('/v1/auth/login') || rawAuth.includes('code-assistant-api') || (this.config.codemieInstanceUrl && this.config.codemieInstanceUrl.includes('epam.com'))) {
      const baseClean = (rawAuth.includes('/v1/auth/login') 
        ? rawAuth 
        : (this.config.codemieInstanceUrl?.includes('code-assistant-api') 
            ? `${this.config.codemieInstanceUrl}/v1/auth/login` 
            : `${this.config.codemieInstanceUrl || 'https://codemie.lab.epam.com'}/code-assistant-api/v1/auth/login`)).replace(/\/$/, '');
      authUrlString = `${baseClean}/${port}`;
    } else {
      const authUrl = new URL(this.config.codemieAuthUrl);
      authUrl.searchParams.append('client_id', this.config.clientId);
      authUrl.searchParams.append('redirect_uri', redirectUri);
      authUrl.searchParams.append('response_type', 'code');
      authUrl.searchParams.append('scope', this.config.scopes.join(' '));
      authUrl.searchParams.append('state', state);
      authUrl.searchParams.append('code_challenge', challenge);
      authUrl.searchParams.append('code_challenge_method', 'S256');
      authUrlString = authUrl.toString();
    }

    this.updateState({
      status: 'waiting_browser',
      message: 'Esperando autorización en el navegador...',
      authUrl: authUrlString,
    });

    console.log('\n🔐 Abriendo navegador para autenticación con CodeMie...\n');
    console.log(`URL: ${authUrlString}\n`);
    await this.openBrowser(authUrlString);

    return new Promise((resolve, reject) => {
      const timeout = setTimeout(() => {
        this.closeCallbackServer();
        const timeoutError = new Error('Tiempo de espera agotado (5 minutos). Por favor intenta de nuevo.');
        this.updateState({
          status: 'error',
          error: timeoutError.message,
          message: timeoutError.message,
        });
        reject(timeoutError);
      }, 5 * 60 * 1000);

      const checkInterval = setInterval(async () => {
        if (this.directToken) {
          clearInterval(checkInterval);
          clearTimeout(timeout);
          resolve(this.directToken);
          return;
        }

        if (this.authorizationCode) {
          clearInterval(checkInterval);
          clearTimeout(timeout);
          try {
            const token = await this.exchangeCodeForToken(this.authorizationCode, verifier, redirectUri);
            resolve(token);
          } catch (error: any) {
            this.updateState({
              status: 'error',
              error: error.message,
              message: error.message,
            });
            reject(error);
          }
        } else if (this.authError) {
          clearInterval(checkInterval);
          clearTimeout(timeout);
          this.closeCallbackServer();
          reject(new Error(this.authError));
        }
      }, 400);
    });
  }

  async refreshToken(refreshToken: string): Promise<AuthToken> {
    const params = new URLSearchParams({
      grant_type: 'refresh_token',
      refresh_token: refreshToken,
      client_id: this.config.clientId,
    });

    if (this.config.clientSecret) {
      params.append('client_secret', this.config.clientSecret);
    }

    const response = await fetch(this.config.codemieTokenUrl, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        'Accept': 'application/json',
      },
      body: params.toString(),
    });

    if (!response.ok) {
      throw new Error(`Fallo al refrescar token: ${response.statusText}`);
    }

    const data = await response.json() as any;

    return {
      accessToken: data.access_token,
      refreshToken: data.refresh_token || refreshToken,
      expiresIn: data.expires_in || 3600,
      tokenType: data.token_type || 'Bearer',
      issuedAt: Date.now(),
    };
  }

  cancel(): void {
    this.closeCallbackServer();
    this.updateState({ status: 'idle', message: 'Autenticación cancelada' });
  }
}
