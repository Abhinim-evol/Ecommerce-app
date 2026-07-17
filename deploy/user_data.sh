#!/bin/bash
# EC2 user-data: runs once on instance boot
set -e

yum update -y
yum install -y python3 python3-pip git

# --- App code: replace with your own git clone URL after you push this code to GitHub ---
cd /home/ec2-user
if [ ! -d "app" ]; then
  git clone __GIT_REPO_URL__ app
fi
cd app

pip3 install -r requirements.txt

cat > .env << EOF
SECRET_KEY=__SECRET_KEY__
DB_USER=__DB_USER__
DB_PASS=__DB_PASS__
DB_HOST=__DB_HOST__
DB_NAME=__DB_NAME__
AWS_REGION=__AWS_REGION__
S3_BUCKET=__S3_BUCKET__
EOF

export FLASK_APP=app.py
flask init-db || true

# Run with gunicorn as a systemd service so it restarts on crash/reboot
cat > /etc/systemd/system/ecommerce.service << 'EOF2'
[Unit]
Description=Ecommerce Flask App
After=network.target

[Service]
WorkingDirectory=/home/ec2-user/app
ExecStart=/usr/bin/python3 -m gunicorn --bind 0.0.0.0:5000 --workers 2 app:app
Restart=always
User=ec2-user

[Install]
WantedBy=multi-user.target
EOF2

systemctl daemon-reload
systemctl enable ecommerce
systemctl start ecommerce
