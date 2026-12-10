#!/usr/bin/env python3
"""
Generate OCI deployment information file.
"""
import argparse
import sys
from pathlib import Path
from datetime import datetime

def generate_oci_info(environment, instance_shape, region, instance_id, public_ip, app_domain):
    """Generate OCI deployment information."""
    
    output_path = Path('./deployment-output/DEPLOYMENT_INFO.txt')
    
    # Read existing content
    if output_path.exists():
        content = output_path.read_text()
    else:
        content = ""
    
    # Append OCI section
    oci_section = f"""

╔════════════════════════════════════════════════════════════════╗
║                 ORACLE CLOUD DEPLOYMENT INFO                  ║
╚════════════════════════════════════════════════════════════════╝

Environment: {environment}
Instance Shape: {instance_shape}
Region: {region}

INSTANCE DETAILS:
  Instance ID: {instance_id}
  Public IP: {public_ip}
  Domain: {app_domain}

WEB ACCESS:
  Application URL: http://{public_ip}:8080
  API Endpoint: http://{public_ip}:8000/api
  Documentation: http://{public_ip}:8000/docs

DEMO ACCOUNTS:
  See DEMO_ACCOUNTS.txt above

RECOMMENDED USERS FOR DEMO:
  • analyst@actionloop.local - Propose analysis
  • approver@actionloop.local - Approve proposals
  • admin@actionloop.local - System administration
  • reviewer1@actionloop.local - Independent reviewer
  • reviewer2@actionloop.local - Independent reviewer

SECURITY NOTES:
  ⚠️ This is a PUBLIC deployment
  • Change all demo passwords immediately
  • Configure firewall rules appropriately
  • Enable SSL/TLS (replace HTTP with HTTPS)
  • Setup backup and disaster recovery
  • Monitor logs and performance
  • Implement access controls

NEXT STEPS:
  1. Access web interface at http://{public_ip}:8080
  2. Login with demo credentials
  3. Configure custom domain and SSL
  4. Update security group rules
  5. Enable monitoring and alerts
  6. Setup automated backups

STOPPING THE INSTANCE:
  oci compute instance terminate --instance-id {instance_id}

COST MANAGEMENT:
  Monitor your Oracle Cloud spending to avoid unexpected charges.
  Always terminate instances when not in use.

Deployed: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}
"""
    
    # Write combined content
    output_path.write_text(content + oci_section)
    print(f"✅ OCI deployment info appended to {output_path}")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Generate OCI deployment info')
    parser.add_argument('--environment', required=True, help='Environment (staging/production)')
    parser.add_argument('--instance-shape', required=True, help='OCI instance shape')
    parser.add_argument('--region', required=True, help='OCI region')
    parser.add_argument('--instance-id', required=True, help='OCI instance ID')
    parser.add_argument('--public-ip', required=True, help='Public IP address')
    parser.add_argument('--app-domain', required=True, help='Application domain')
    
    args = parser.parse_args()
    
    try:
        generate_oci_info(args.environment, args.instance_shape, args.region, 
                         args.instance_id, args.public_ip, args.app_domain)
    except Exception as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        sys.exit(1)
