#!/bin/bash
# ============================================================
# Build and upload the microservice to Cumulocity
# Run this from the microservice/ folder
# ============================================================

SERVICE_NAME="multi-device-simulator"
C8Y_HOST="aramdigi.eu-latest.cumulocity.com"
C8Y_USER="mudhawi.alshiha@capgemini.com"
C8Y_PASS="your_cumulocity_password"   # replace with real password

echo "=== Step 1: Build Docker image ==="
docker build -t $SERVICE_NAME .

echo "=== Step 2: Save Docker image to tar ==="
docker save $SERVICE_NAME > image.tar

echo "=== Step 3: Package into zip for Cumulocity ==="
zip $SERVICE_NAME.zip cumulocity.json image.tar

echo "=== Step 4: Upload to Cumulocity ==="
curl -X POST \
  https://$C8Y_HOST/application/applications \
  -u "$C8Y_USER:$C8Y_PASS" \
  -H "Content-Type: application/vnd.com.nsn.cumulocity.application+json" \
  -H "Accept: application/vnd.com.nsn.cumulocity.application+json" \
  -d "{
    \"name\": \"$SERVICE_NAME\",
    \"type\": \"MICROSERVICE\",
    \"key\": \"$SERVICE_NAME-key\"
  }"

echo ""
echo "=== Step 5: Upload the zip binary ==="
APP_ID=$(curl -s \
  "https://$C8Y_HOST/application/applications?pageSize=100" \
  -u "$C8Y_USER:$C8Y_PASS" \
  -H "Accept: application/json" | python3 -c "
import sys, json
apps = json.load(sys.stdin).get('applications', [])
for a in apps:
    if a.get('name') == '$SERVICE_NAME':
        print(a.get('id'))
        break
")

echo "App ID: $APP_ID"

curl -X POST \
  "https://$C8Y_HOST/application/applications/$APP_ID/binaries" \
  -u "$C8Y_USER:$C8Y_PASS" \
  -H "Accept: application/json" \
  -F "file=@$SERVICE_NAME.zip"

echo ""
echo "=== Done! ==="
echo "Go to Cumulocity Administration -> Applications -> $SERVICE_NAME"
echo "Subscribe to it and your simulator will run permanently."
