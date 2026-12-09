/**
 * Codemie Proxy Client
 * Connects to CodeMie proxy or directly to CodeMie API
 */

import { CredentialResolver, ResolvedCredentials } from '../auth/credential-resolver';

export interface ProxyRequest {
  method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH';
  path: string;
  headers?: Record<string, string>;
  body?: any;
  stream?: boolean;
}

export interface ProxyResponse {
  status: number;
  headers: Record<string, string>;
  body: any;
  data?: string;
}

export class CodemieProxyClient {
  private credentialResolver: CredentialResolver;
  private cachedCredentials: ResolvedCredentials | null = null;
  private credentialRefreshTime: number = 0;

  constructor(configPath?: string, credentialResolver?: CredentialResolver) {
    this.credentialResolver = credentialResolver || new CredentialResolver(configPath);
  }

  getCredentialResolver(): CredentialResolver {
    return this.credentialResolver;
  }

  private async getValidCredentials(): Promise<ResolvedCredentials> {
    const now = Date.now();

    if (
      this.cachedCredentials &&
      now - this.credentialRefreshTime < 60000
    ) {
      if (!this.credentialResolver.isTokenExpired(this.cachedCredentials)) {
        return this.cachedCredentials;
      }
    }

    this.cachedCredentials = await this.credentialResolver.resolveCredentials();
    this.credentialRefreshTime = now;

    return this.cachedCredentials;
  }

  getBaseTargetUrl(): string {
    const proxyUrl = this.credentialResolver.getProxyUrl();
    const instanceUrl = this.credentialResolver.getInstanceUrl();

    // If proxyUrl is configured and not default localhost, or if instanceUrl is provided
    let url = proxyUrl;
    if ((!url || url === 'http://localhost:8000') && instanceUrl) {
      url = instanceUrl;
    }

    if (url.endsWith('/')) {
      url = url.slice(0, -1);
    }
    return url;
  }

  async request(req: ProxyRequest): Promise<ProxyResponse> {
    const credentials = await this.getValidCredentials();
    const baseUrl = this.getBaseTargetUrl();

    let path = req.path;
    if (!path.startsWith('/')) {
      path = `/${path}`;
    }

    const url = `${baseUrl}${path}`;

    const headers: Record<string, string> = {
      'Authorization': `${credentials.tokenType || 'Bearer'} ${credentials.accessToken}`,
      'Content-Type': 'application/json',
      'User-Agent': 'OpenCode/1.0',
      ...req.headers,
    };

    const fetchOptions: RequestInit = {
      method: req.method,
      headers,
    };

    if (req.body) {
      fetchOptions.body = typeof req.body === 'string'
        ? req.body
        : JSON.stringify(req.body);
    }

    try {
      const response = await fetch(url, fetchOptions);

      const contentType = response.headers.get('content-type');
      let body: any = null;

      if (contentType?.includes('application/json')) {
        body = await response.json();
      } else {
        body = await response.text();
      }

      return {
        status: response.status,
        headers: Object.fromEntries(response.headers.entries()),
        body,
      };
    } catch (error: any) {
      throw new Error(`Conexión con CodeMie falló en ${url}: ${error.message || error}`);
    }
  }

  async getAvailableModels(): Promise<string[]> {
    // Try standard OpenAI /v1/models endpoint
    const candidatePaths = ['/v1/models', '/api/v1/models', '/models'];

    for (const path of candidatePaths) {
      try {
        const response = await this.request({
          method: 'GET',
          path,
        });

        if (response.status === 200) {
          if (Array.isArray(response.body)) {
            return response.body.map((m: any) => m.id || m.name || m);
          }
          if (response.body && Array.isArray(response.body.data)) {
            return response.body.data.map((m: any) => m.id || m.name || m);
          }
          if (response.body && Array.isArray(response.body.models)) {
            return response.body.models.map((m: any) => m.id || m.name || m);
          }
        }
      } catch {
        // Continue to next candidate
      }
    }

    // Default common enterprise CodeMie models
    return [
      'claude-3-5-sonnet-20241022',
      'claude-3-5-sonnet',
      'claude-3-opus',
      'claude-3-haiku',
      'gpt-4o',
      'gpt-4-turbo',
      'gpt-3.5-turbo',
    ];
  }

  async testConnection(): Promise<{ ok: boolean; message: string; status?: number; targetUrl: string }> {
    const targetUrl = this.getBaseTargetUrl();
    try {
      // Check credentials first
      const creds = await this.getValidCredentials();
      if (!creds || !creds.accessToken) {
        return { ok: false, message: 'No hay token de autenticación guardado', targetUrl };
      }

      // Try info or models
      const testPaths = ['/v1/models', '/api/v1/models', '/info', '/health', '/'];
      for (const p of testPaths) {
        try {
          const res = await this.request({ method: 'GET', path: p });
          if (res.status >= 200 && res.status < 300) {
            return { ok: true, message: `Conexión exitosa (HTTP ${res.status})`, status: res.status, targetUrl };
          }
          if (res.status === 401 || res.status === 403) {
            return { ok: false, message: `Token rechazado (HTTP ${res.status}). Necesitas autenticarte de nuevo.`, status: res.status, targetUrl };
          }
        } catch {}
      }

      return {
        ok: false,
        message: `No se pudo conectar a ${targetUrl}. Asegúrate de que el servidor o proxy esté activo.`,
        targetUrl,
      };
    } catch (error: any) {
      return {
        ok: false,
        message: error.message || 'Error al conectar',
        targetUrl,
      };
    }
  }

  async callLLM(model: string, messages: any[], options?: any): Promise<string> {
    const payload = {
      model,
      messages,
      stream: false,
      ...options,
    };

    const response = await this.request({
      method: 'POST',
      path: '/v1/chat/completions',
      body: payload,
    });

    if (response.status !== 200) {
      const errMsg = response.body?.error?.message || response.body?.detail || JSON.stringify(response.body);
      throw new Error(`LLM call failed (${response.status}): ${errMsg}`);
    }

    const firstChoice = response.body.choices?.[0];
    return firstChoice?.message?.content || '';
  }

  async *streamLLM(
    model: string,
    messages: any[],
    options?: any
  ): AsyncGenerator<string> {
    const credentials = await this.getValidCredentials();
    const baseUrl = this.getBaseTargetUrl();
    const url = `${baseUrl}/v1/chat/completions`;

    const payload = {
      model,
      messages,
      stream: true,
      ...options,
    };

    const headers: Record<string, string> = {
      'Authorization': `${credentials.tokenType || 'Bearer'} ${credentials.accessToken}`,
      'Content-Type': 'application/json',
      'User-Agent': 'OpenCode/1.0',
    };

    const response = await fetch(url, {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      const err = await response.text();
      throw new Error(`HTTP ${response.status}: ${err}`);
    }

    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('No streaming body available');
    }

    const decoder = new TextDecoder();
    let buffer = '';

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          const trimmed = line.trim();
          if (trimmed.startsWith('data: ')) {
            const data = trimmed.slice(6);
            if (data === '[DONE]') continue;
            try {
              const json = JSON.parse(data);
              const content = json.choices?.[0]?.delta?.content;
              if (content) {
                yield content;
              }
            } catch {}
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  }

  async logout(): Promise<void> {
    await this.credentialResolver.clearCredentials();
    this.cachedCredentials = null;
  }
}
