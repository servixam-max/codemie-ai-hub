/**
 * Auth Command
 * Handles authentication-related commands
 */

import { OpenCodeAuthCLI } from '../../auth/opencode-auth-cli';

export async function runAuthCommand(command: string, args: string[]): Promise<void> {
  const cli = new OpenCodeAuthCLI();

  switch (command) {
    case 'app':
    case 'ui':
    case 'gui': {
      const { startServer } = await import('../../server/index');
      await startServer(true);
      break;
    }
    case 'setup':
      await cli.setup();
      break;
    case 'login':
      await cli.login();
      break;
    case 'logout':
      await cli.logout();
      break;
    case 'status':
      await cli.status();
      break;
    case 'refresh':
      await cli.refresh();
      break;
    case 'test':
      await cli.testConnection();
      break;
    default:
      console.log(`Comando desconocido: auth ${command}\n`);
      console.log('Subcomandos disponibles:');
      console.log('  opencode auth app          - Iniciar aplicación web visual');
      console.log('  opencode auth setup        - Inicializar configuración');
      console.log('  opencode auth login        - Autenticarse con Codemie');
      console.log('  opencode auth logout       - Cerrar sesión');
      console.log('  opencode auth status       - Ver estado de autenticación');
      console.log('  opencode auth refresh      - Refrescar token');
      console.log('  opencode auth test         - Probar conexión con proxy\n');
  }
}
