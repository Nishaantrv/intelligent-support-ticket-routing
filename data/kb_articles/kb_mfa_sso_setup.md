---
id: KB-103
title: Configuring SAML SSO and Resetting MFA Authenticator Devices
category: Account & Access
auto_resolvable: true
tags: sso, saml, okta, azure ad, mfa, 2fa, authenticator, two-factor
---

# Configuring SAML SSO and Resetting MFA Devices

## SAML 2.0 SSO Setup (Pro & Enterprise)
1. Go to **Organization Settings → Security → Single Sign-On**.
2. Upload your Identity Provider (Okta, Entra ID, Google Workspace) Metadata XML.
3. Copy the CloudPulse ACS URL (`https://auth.cloudpulse.io/sso/acs`) and Entity ID into your IdP.
4. Click **Test Connection** before toggling **Enforce SSO**.

## Lost MFA / 2FA Device
- Use one of your 8 single-use recovery codes saved during enrollment.
- If you do not have recovery codes, any **Organization Owner** can reset your MFA device under **Settings → Members → Reset 2FA**.
- If you are the sole Organization Owner locked out of MFA, human identity verification by Account Support is required.
