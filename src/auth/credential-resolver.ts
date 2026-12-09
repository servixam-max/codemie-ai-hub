/**
 * OpenCode Credential Resolver
 * Manages configuration and stored authentication tokens
 */

import * as fs from 'fs';
import * as path from 'path';
import * as os from 'os';
import { KeychainManager } from './keychain-manager';

export interface ResolvedCredentials {
  accessToken: string;
  refreshToken?: string;
  expiresIn: number;
  tokenType: string;
  issuedAt: number;
  source: 'keychain' | 'env' | 'config-file';
  userEmail?: string;
  userName?: string;
}

export interface CredentialConfig {
  auth: {
    type: 'codemie-sso' | 'jwt' | 'api-key';
    codemieProxyUrl: string;
    codemieInstanceUrl?: string;
    clientId?: string;
    keychain?: {
      service: string;
      account: string;
    };
  };
  token?: {
    accessToken: string;
    refreshToken?: string;
    expiresIn: number;
    tokenType: string;
    issuedAt: number;
    userEmail?: string;
    userName?: string;
  };
}

export class CredentialResolver {
  private keychainManager: KeychainManager;
  private configPath: string;
  private config: CredentialConfig | null = null;

  constructor(configPath?: string) {
    this.keychainManager = new KeychainManager();
    this.configPath = configPath || path.join(os.homedir(), '.opencode', 'opencode-cli.config.json');
  }

  getConfigPath(): string {
    return this.configPath;
  }

  loadConfig(reload: boolean = false): CredentialConfig {
    if (this.config && !reload) {
      return this.config;
    }

    if (!fs.existsSync(this.configPath)) {
      // Create default config if not exists
      return this.initializeDefaultConfig();
    }

    try {
      const content = fs.readFileSync(this.configPath, 'utf-8');
      this.config = JSON.parse(content);
      return this.config!;
    } catch {
      return this.initializeDefaultConfig();
    }
  }

  private initializeDefaultConfig(): CredentialConfig {
    const configDir = path.dirname(this.configPath);
    if (!fs.existsSync(configDir)) {
      fs.mkdirSync(configDir, { recursive: true, mode: 0o700 });
    }

    const initialConfig: CredentialConfig = {
      auth: {
        type: 'codemie-sso',
        codemieProxyUrl: 'http://127.0.0.1:4001',
        codemieInstanceUrl: '',
        clientId: 'opencode-client',
        keychain: {
          service: 'codemie',
          account: 'opencode-token',
        },
      },
    };

    fs.writeFileSync(this.configPath, JSON.stringify(initialConfig, null, 2), {
      mode: 0o600,
    });

    this.config = initialConfig;
    return this.config!;
  }

  updateConfig(updates: Partial<CredentialConfig['auth']>): CredentialConfig {
    const config = this.loadConfig();
    config.auth = { ...config.auth, ...updates };

    const configDir = path.dirname(this.configPath);
    if (!fs.existsSync(configDir)) {
      fs.mkdirSync(configDir, { recursive: true, mode: 0o700 });
    }

    fs.writeFileSync(this.configPath, JSON.stringify(config, null, 2), {
      mode: 0o600,
    });

    this.config = config;
    return config;
  }

  async resolveCredentials(): Promise<ResolvedCredentials> {
    // Priority 1: Environment variables
    const envToken = process.env.OPENCODE_ACCESS_TOKEN || process.env.CODEMIE_TOKEN;
    if (envToken) {
      const parsedClaims = this.parseJwtClaims(envToken);
      return {
        accessToken: envToken,
        refreshToken: process.env.OPENCODE_REFRESH_TOKEN,
        expiresIn: parseInt(process.env.OPENCODE_EXPIRES_IN || '3600'),
        tokenType: process.env.OPENCODE_TOKEN_TYPE || 'Bearer',
        issuedAt: parseInt(process.env.OPENCODE_ISSUED_AT || Date.now().toString()),
        source: 'env',
        userEmail: parsedClaims?.email,
        userName: parsedClaims?.name,
      };
    }

    const config = this.loadConfig();

    // Priority 2: System Keychain
    if (config.auth.keychain) {
      try {
        const token = await this.keychainManager.getCredential(
          config.auth.keychain.service,
          config.auth.keychain.account
        );

        if (token) {
          const parsed = this.parseTokenMetadata(token);
          const parsedClaims = this.parseJwtClaims(parsed.accessToken);
          return {
            accessToken: parsed.accessToken,
            refreshToken: parsed.refreshToken,
            expiresIn: parsed.expiresIn,
            tokenType: parsed.tokenType || 'Bearer',
            issuedAt: parsed.issuedAt || Date.now(),
            source: 'keychain',
            userEmail: parsed.userEmail || parsedClaims?.email,
            userName: parsed.userName || parsedClaims?.name,
          };
        }
      } catch {
        // Fallback to config file
      }
    }

    // Priority 3: Config file
    const fileToken = this.getTokenFromConfigFile();
    if (fileToken) {
      const parsed = this.parseTokenMetadata(fileToken);
      const parsedClaims = this.parseJwtClaims(parsed.accessToken);
      return {
        accessToken: parsed.accessToken,
        refreshToken: parsed.refreshToken,
        expiresIn: parsed.expiresIn,
        tokenType: parsed.tokenType || 'Bearer',
        issuedAt: parsed.issuedAt || Date.now(),
        source: 'config-file',
        userEmail: parsed.userEmail || parsedClaims?.email,
        userName: parsed.userName || parsedClaims?.name,
      };
    }

    throw new Error('No se encontraron credenciales. Inicia sesión en la aplicación.');
  }

  isTokenExpired(credentials: ResolvedCredentials): boolean {
    const expirationTime = credentials.issuedAt + credentials.expiresIn * 1000;
    return Date.now() > expirationTime - 5 * 60 * 1000;
  }

  async storeCredentials(
    accessToken: string,
    refreshToken?: string,
    expiresIn: number = 3600,
    userEmail?: string,
    userName?: string
  ): Promise<void> {
    const config = this.loadConfig();

    const parsedClaims = this.parseJwtClaims(accessToken);

    const tokenData = {
      accessToken,
      refreshToken,
      expiresIn,
      tokenType: 'Bearer',
      issuedAt: Date.now(),
      userEmail: userEmail || parsedClaims?.email,
      userName: userName || parsedClaims?.name,
    };

    const tokenString = JSON.stringify(tokenData);

    if (config.auth.keychain) {
      try {
        await this.keychainManager.setCredential(
          config.auth.keychain.service,
          config.auth.keychain.account,
          tokenString
        );
      } catch {
        // Keychain failed, save to config file
      }
    }

    this.storeTokenInConfigFile(tokenData);
  }

  async clearCredentials(): Promise<void> {
    const config = this.loadConfig();

    if (config.auth.keychain) {
      try {
        await this.keychainManager.setCredential(
          config.auth.keychain.service,
          config.auth.keychain.account,
          ''
        );
      } catch {}
    }

    this.clearTokenFromConfigFile();
  }

  private parseJwtClaims(token: string): { email?: string; name?: string } | null {
    try {
      const parts = token.split('.');
      if (parts.length === 3) {
        const payload = JSON.parse(Buffer.from(parts[1], 'base64url').toString('utf-8'));
        return {
          email: payload.email || payload.upn || payload.preferred_username,
          name: payload.name || payload.given_name,
        };
      }
    } catch {}
    return null;
  }

  private parseTokenMetadata(encoded: string): any {
    try {
      return JSON.parse(encoded);
    } catch {
      return {
        accessToken: encoded,
        expiresIn: 3600,
        tokenType: 'Bearer',
        issuedAt: Date.now(),
      };
    }
  }

  private storeTokenInConfigFile(tokenData: any): void {
    const config = this.loadConfig();
    config.token = tokenData;

    const configDir = path.dirname(this.configPath);
    if (!fs.existsSync(configDir)) {
      fs.mkdirSync(configDir, { recursive: true, mode: 0o700 });
    }

    fs.writeFileSync(this.configPath, JSON.stringify(config, null, 2), {
      mode: 0o600,
    });
    this.config = config;
  }

  private getTokenFromConfigFile(): string | null {
    const config = this.loadConfig();
    const token = config.token;

    if (!token) {
      return null;
    }

    if (typeof token === 'string') {
      return token;
    }

    return JSON.stringify(token);
  }

  private clearTokenFromConfigFile(): void {
    const config = this.loadConfig();
    delete config.token;

    fs.writeFileSync(this.configPath, JSON.stringify(config, null, 2), {
      mode: 0o600,
    });
    this.config = config;
  }

  getProxyUrl(): string {
    const config = this.loadConfig();
    return config.auth.codemieProxyUrl || 'http://localhost:8000';
  }

  getInstanceUrl(): string {
    const config = this.loadConfig();
    return config.auth.codemieInstanceUrl || '';
  }

  static async initializeConfig(
    codemieProxyUrl: string = 'http://localhost:8000',
    codemieInstanceUrl: string = ''
  ): Promise<string> {
    const configDir = path.join(os.homedir(), '.opencode');
    const configPath = path.join(configDir, 'opencode-cli.config.json');

    if (!fs.existsSync(configDir)) {
      fs.mkdirSync(configDir, { recursive: true, mode: 0o700 });
    }

    const config: CredentialConfig = {
      auth: {
        type: 'codemie-sso',
        codemieProxyUrl,
        codemieInstanceUrl,
        clientId: 'opencode-client',
        keychain: {
          service: 'codemie',
          account: 'opencode-token',
        },
      },
    };

    fs.writeFileSync(configPath, JSON.stringify(config, null, 2), {
      mode: 0o600,
    });

    return configPath;
  }
}
