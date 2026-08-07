# HeatSync AI Android client

React Native client generated on the stable Expo SDK 57 line (React Native 0.86), targeting Android 7+ / API 36. It implements the eight requested views:

1. Welcome and previous analyses
2. Worksite setup
3. Excel upload and row-level validation
4. Weather overview with source label and hourly values
5. Concern-level dashboard
6. Color-coded task list
7. Task details, verified score/weather/recommendations, grounded Q&A, and supervisor decisions
8. Original-versus-revised comparison

## Run on Android

Expo SDK 57 requires Node.js 22.13 or newer. Start the backend first, then from `mobile`:

```powershell
Copy-Item .env.example .env
npm install
npm run android
```

`10.0.2.2` reaches the host computer from the standard Android emulator. For a physical device, replace it with the development machine's LAN IP. For a deployed backend, use an HTTPS URL:

```text
EXPO_PUBLIC_API_URL=https://api.example.com/api/v1
```

Run `npm run typecheck` before packaging. Document selection uses Expo's Android system picker with `copyToCacheDirectory: true`, so the workbook can be uploaded immediately.

The app never calculates a score or edits a backend conflict result. Its only write operations are worksite creation, schedule upload, optional supervisor modifications (revalidated server-side), and accept/reject/modify decisions.

