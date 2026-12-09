#!/usr/bin/env node

/**
 * OpenCode CLI
 * Command-line interface for OpenCode
 */

import { runAuthCommand } from './commands/auth-command';

async function main() {
  const args = process.argv.slice(2);
  const [command, subcommand, ...rest] = args;

  if (!command) {
    showHelp();
    return;
  }

  try {
    switch (command) {
      case 'auth':
        await runAuthCommand(subcommand, rest);
        break;

      case 'proxy':
        if (subcommand === 'test') {
          const { CodemieProxyClient } = await import('../proxy/codemie-proxy-client');
          const client = new CodemieProxyClient();
          const isConnected = await client.testConnection();
          console.log(isConnected ? '✅ Proxy conectado' : '❌ Proxy desconectado');
        }
        break;

      case '--help':
      case '-h':
      case 'help':
        showHelp();
        break;

      case '--version':
      case '-v':
      case 'version':
        console.log('OpenCode v1.0.0');
        break;

      default:
        console.log(`Comando desconocido: ${command}`);
        showHelp();
        process.exit(1);
    }
  } catch (error) {
    console.error('Error:', error instanceof Error ? error.message : error);
    process.exit(1);
  }
}

function showHelp() {
  console.log(`
🚀 OpenCode v1.0.0

USAGE:
  opencode <command> [options]

COMMANDS:
  auth <subcommand>     Manage authentication
    setup               Initialize OpenCode configuration
    login               Login with Codemie SSO
    logout              Logout from OpenCode
    status              Show authentication status
    refresh             Refresh authentication token
    test                Test Codemie proxy connection

  proxy test            Test proxy connection

  help                  Show this help message
  version               Show version

EXAMPLES:
  $ opencode auth setup
  $ opencode auth login
  $ opencode auth status
  $ opencode proxy test

For more info, visit: https://opencode.dev
  `);
}

main().catch(error => {
  console.error('Fatal error:', error);
  process.exit(1);
});
