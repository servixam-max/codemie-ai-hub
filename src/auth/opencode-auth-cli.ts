/**
 * OpenCode Authentication CLI Commands
 */

import { CodemieSSOAuthenticator, AuthConfig } from './auth-sso';
import { CredentialResolver } from './credential-resolver';
import { CodemieProxyClient } from '../proxy/codemie-proxy-client';

export class OpenCodeAuthCLI {
  private credentialResolver: CredentialResolver;
  private proxyClient: CodemieProxyClient;

  constructor() {
    this.credentialResolver = new CredentialResolver();
    this.proxyClient = new CodemieProxyClient();
  }

  async setup(): Promise<void> {
    console.log('\n🚀 OpenCode Setup\n');
    console.log('This will configure OpenCode to use your Codemie account.\n');

    try {
      await CredentialResolver.initializeConfig();
      console.log('\nConfig initialized. Next, you need to authenticate.\n');
      console.log('Run: npm run auth:login\n');
    } catch (error) {
      console.error('❌ Setup failed:', error);
      process.exit(1);
    }
  }

  async login(): Promise<void> {
    console.log('\n🔐 OpenCode Login\n');

    try {
      try {
        const creds = await this.credentialResolver.resolveCredentials();
        if (!this.credentialResolver.isTokenExpired(creds)) {
          console.log('✅ Already authenticated');
          console.log(`Token source: ${creds.source}`);
          console.log(`Expires in: ${this.formatExpiresIn(creds)}\n`);
          return;
        }
      } catch {
        // Not authenticated
      }

      const proxyUrl = this.credentialResolver.getProxyUrl();
      console.log(`Using Codemie proxy: ${proxyUrl}\n`);

      await this.loginWithSSO();
    } catch (error) {
      console.error('❌ Login failed:', error);
      process.exit(1);
    }
  }

  private async loginWithSSO(): Promise<void> {
    console.log('Starting SSO authentication...\n');

    const authConfig: AuthConfig = {
      codemieAuthUrl: 'https://auth.codemie.ai/oauth/authorize',
      codemieTokenUrl: 'https://auth.codemie.ai/oauth/token',
      clientId: process.env.CODEMIE_CLIENT_ID || 'opencode-client',
      clientSecret: process.env.CODEMIE_CLIENT_SECRET || '',
      redirectUri: 'http://localhost:8080/callback',
      scopes: ['openid', 'profile', 'email', 'api'],
    };

    const authenticator = new CodemieSSOAuthenticator(authConfig);

    try {
      const token = await authenticator.authenticate();

      await this.credentialResolver.storeCredentials(
        token.accessToken,
        token.refreshToken,
        token.expiresIn
      );

      console.log('\n✅ Successfully authenticated with Codemie!\n');

      const isConnected = await this.proxyClient.testConnection();
      if (isConnected) {
        console.log('✅ Connected to Codemie proxy\n');

        try {
          const models = await this.proxyClient.getAvailableModels();
          console.log('📦 Available models:');
          models.forEach((model) => console.log(`   - ${model}`));
          console.log('');
        } catch (error) {
          console.warn('⚠️  Could not fetch available models');
        }
      } else {
        console.warn('⚠️  Could not connect to Codemie proxy');
      }
    } catch (error) {
      console.error('❌ SSO authentication failed:', error);
      throw error;
    }
  }

  async status(): Promise<void> {
    console.log('\n📊 OpenCode Authentication Status\n');

    try {
      const credentials = await this.credentialResolver.resolveCredentials();

      console.log(`✅ Authenticated`);
      console.log(`   Source: ${credentials.source}`);
      console.log(`   Token Type: ${credentials.tokenType}`);
      console.log(`   Expires in: ${this.formatExpiresIn(credentials)}`);
      console.log('');

      const isConnected = await this.proxyClient.testConnection();
      console.log(`Proxy Status: ${isConnected ? '✅ Connected' : '❌ Disconnected'}`);

      if (isConnected) {
        try {
          const models = await this.proxyClient.getAvailableModels();
          console.log(`Available Models: ${models.length}`);
          if (models.length > 0) {
            models.slice(0, 5).forEach((model) => console.log(`  - ${model}`));
            if (models.length > 5) {
              console.log(`  ... and ${models.length - 5} more`);
            }
          }
        } catch {
          console.log('Could not fetch models');
        }
      }

      console.log('');
    } catch (error) {
      console.log('❌ Not authenticated');
      console.log('\nTo authenticate, run: npm run auth:login\n');
    }
  }

  async logout(): Promise<void> {
    console.log('\n👋 Logging out...\n');

    try {
      await this.proxyClient.logout();
      console.log('✅ Logged out successfully\n');
    } catch (error) {
      console.error('❌ Logout failed:', error);
      process.exit(1);
    }
  }

  private formatExpiresIn(credentials: any): string {
    const expiresAt = new Date(
      credentials.issuedAt + credentials.expiresIn * 1000
    );
    const now = new Date();
    const diff = expiresAt.getTime() - now.getTime();

    if (diff < 0) {
      return 'Expired';
    }

    const hours = Math.floor(diff / (1000 * 60 * 60));
    const minutes = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60));

    if (hours > 0) {
      return `${hours}h ${minutes}m`;
    }
    return `${minutes}m`;
  }

  async refresh(): Promise<void> {
    console.log('\n🔄 Refreshing credentials...\n');

    try {
      const credentials = await this.credentialResolver.resolveCredentials();

      if (!credentials.refreshToken) {
        console.log('❌ No refresh token available');
        console.log('Please login again: npm run auth:login\n');
        return;
      }

      const authConfig: AuthConfig = {
        codemieAuthUrl: 'https://auth.codemie.ai/oauth/authorize',
        codemieTokenUrl: 'https://auth.codemie.ai/oauth/token',
        clientId: process.env.CODEMIE_CLIENT_ID || 'opencode-client',
        clientSecret: process.env.CODEMIE_CLIENT_SECRET || '',
        redirectUri: 'http://localhost:8080/callback',
        scopes: ['openid', 'profile', 'email', 'api'],
      };

      const authenticator = new CodemieSSOAuthenticator(authConfig);
      const newToken = await authenticator.refreshToken(credentials.refreshToken);

      await this.credentialResolver.storeCredentials(
        newToken.accessToken,
        newToken.refreshToken,
        newToken.expiresIn
      );

      console.log('✅ Credentials refreshed successfully\n');
    } catch (error) {
      console.error('❌ Token refresh failed:', error);
      process.exit(1);
    }
  }

  async testConnection(): Promise<void> {
    console.log('\n🔗 Testing Codemie proxy connection...\n');

    try {
      const isConnected = await this.proxyClient.testConnection();

      if (isConnected) {
        console.log('✅ Successfully connected to Codemie proxy\n');

        try {
          const models = await this.proxyClient.getAvailableModels();
          console.log(`✅ Retrieved ${models.length} available models\n`);
        } catch (error) {
          console.warn('⚠️  Connected but could not fetch models:', error);
        }
      } else {
        console.log('❌ Failed to connect to Codemie proxy');
        console.log('\nMake sure:');
        console.log('  1. Codemie is running locally');
        console.log('  2. You are authenticated (npm run auth:status)');
        console.log('  3. The proxy URL is correct in config\n');
      }
    } catch (error) {
      console.error('❌ Connection test failed:', error);
      process.exit(1);
    }
  }
}
