/**
 * Cross-Platform Keychain Manager
 * Safely handles credentials across Windows, macOS, and Linux
 */

import { exec } from 'child_process';
import { promisify } from 'util';

const execAsync = promisify(exec);

export class KeychainManager {
  private platform: string = process.platform;

  private getServiceName(service: string): string {
    return `OpenCode/${service}`;
  }

  private async getWindowsCredential(service: string, account: string): Promise<string | null> {
    try {
      // Check if CredentialManager module or cmdkey has the target
      const psCommand = `
        if (Get-Command Get-StoredCredential -ErrorAction SilentlyContinue) {
          $cred = Get-StoredCredential -UserName "${account}" -AsPlainText -ErrorAction SilentlyContinue
          if ($cred) { Write-Output $cred.GetNetworkCredential().Password }
        }
      `;

      const { stdout } = await execAsync(`powershell -NoProfile -Command "${psCommand.replace(/\n/g, ' ')}"`, {
        encoding: 'utf-8',
        timeout: 3000,
      });

      return stdout.trim() || null;
    } catch {
      return null;
    }
  }

  private async setWindowsCredential(
    service: string,
    account: string,
    password: string
  ): Promise<void> {
    const serviceName = this.getServiceName(service);
    try {
      const psCommand = `
        if (Get-Command New-StoredCredential -ErrorAction SilentlyContinue) {
          $SecurePassword = ConvertTo-SecureString -String '${password.replace(/'/g, "''")}' -AsPlainText -Force
          New-StoredCredential -UserName '${account}' -Password $SecurePassword -Persist LocalMachine -Target '${serviceName}'
        } else {
          throw "CredentialManager module not installed"
        }
      `;

      await execAsync(`powershell -NoProfile -Command "${psCommand.replace(/\n/g, ' ')}"`, {
        timeout: 3000,
      });
    } catch (err) {
      // Fallback cleanly to config file without crashing
      throw new Error(`Windows Credential Manager unavailable, fallback required`);
    }
  }

  private async getMacOSCredential(service: string, account: string): Promise<string | null> {
    try {
      const { stdout } = await execAsync(
        `security find-generic-password -s "${service}" -a "${account}" -w`,
        { encoding: 'utf-8', timeout: 3000 }
      );
      return stdout.trim() || null;
    } catch {
      return null;
    }
  }

  private async setMacOSCredential(
    service: string,
    account: string,
    password: string
  ): Promise<void> {
    try {
      await execAsync(`security find-generic-password -s "${service}" -a "${account}" -q`);
      await execAsync(`security delete-generic-password -s "${service}" -a "${account}"`);
    } catch {
      // Doesn't exist yet
    }

    await execAsync(
      `security add-generic-password -s "${service}" -a "${account}" -w "${password}" -A`,
      { timeout: 3000 }
    );
  }

  private async getLinuxCredential(service: string, account: string): Promise<string | null> {
    try {
      const { stdout } = await execAsync(
        `secret-tool lookup service "${service}" username "${account}"`,
        { encoding: 'utf-8', timeout: 3000 }
      );
      return stdout.trim() || null;
    } catch {
      return null;
    }
  }

  private async setLinuxCredential(
    service: string,
    account: string,
    password: string
  ): Promise<void> {
    const label = `OpenCode ${service} (${account})`;
    const { spawn } = require('child_process');

    return new Promise((resolve, reject) => {
      const proc = spawn('secret-tool', [
        'store',
        '--label',
        label,
        'service',
        service,
        'username',
        account,
      ]);

      let error = '';
      proc.stderr.on('data', (data: any) => {
        error += data.toString();
      });

      proc.on('close', (code: number) => {
        if (code !== 0) {
          reject(new Error(`secret-tool failed: ${error}`));
        } else {
          resolve();
        }
      });

      proc.stdin.write(password);
      proc.stdin.end();
    });
  }

  async getCredential(service: string, account: string): Promise<string | null> {
    const serviceName = this.getServiceName(service);

    try {
      if (this.platform === 'win32') {
        return await this.getWindowsCredential(serviceName, account);
      } else if (this.platform === 'darwin') {
        return await this.getMacOSCredential(serviceName, account);
      } else if (this.platform === 'linux') {
        return await this.getLinuxCredential(serviceName, account);
      }
    } catch {
      // Ignored, will fallback
    }

    return null;
  }

  async setCredential(
    service: string,
    account: string,
    password: string
  ): Promise<void> {
    const serviceName = this.getServiceName(service);

    if (this.platform === 'win32') {
      return await this.setWindowsCredential(serviceName, account, password);
    } else if (this.platform === 'darwin') {
      return await this.setMacOSCredential(serviceName, account, password);
    } else if (this.platform === 'linux') {
      return await this.setLinuxCredential(serviceName, account, password);
    }
  }

  async credentialExists(service: string, account: string): Promise<boolean> {
    const credential = await this.getCredential(service, account);
    return credential !== null;
  }
}
