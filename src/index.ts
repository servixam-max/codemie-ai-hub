/**
 * OpenCode - Main Entry Point
 * Launches the web application dashboard or CLI
 */

import { startServer } from './server/index';

async function main() {
  const args = process.argv.slice(2);
  const shouldOpen = !args.includes('--no-open');
  await startServer(shouldOpen);
}

main().catch((err) => {
  console.error('Error al iniciar OpenCode:', err);
  process.exit(1);
});
