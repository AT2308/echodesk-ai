"""Launch the local phone adapter without writing a token to disk."""
import os
import re
import getpass
import uvicorn
from urllib.parse import urlsplit

def main():
    value=input("Public HTTPS tunnel hostname for port 8003: ").strip().lower()
    parsed=urlsplit(value if '://' in value else 'https://'+value)
    if (parsed.scheme!='https' or parsed.path not in ('','/') or parsed.query or parsed.fragment or
        not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+',parsed.netloc)):
        raise SystemExit('Use the HTTPS tunnel hostname without a path, port or query.')
    os.environ['PUBLIC_HOST']=parsed.netloc
    token=os.getenv('TWILIO_AUTH_TOKEN') or getpass.getpass('Twilio Auth Token (hidden): ').strip()
    if not token:raise SystemExit("Missing token.")
    os.environ['TWILIO_AUTH_TOKEN']=token
    print(f"Incoming voice webhook · POST https://{parsed.netloc}/voice")
    uvicorn.run('echodesk_studio_v6.phone:app',host='127.0.0.1',port=8003,access_log=False)

if __name__=='__main__':
    main()
