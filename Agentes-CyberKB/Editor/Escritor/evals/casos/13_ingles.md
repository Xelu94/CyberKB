# Threat Intelligence Report: GLASS HERON Campaign Targeting European Logistics

**TLP:** AMBER — limited distribution
**Report ID:** TIR-0417
**Confidence:** moderate

## Executive Summary

Between June and September, our threat intelligence team tracked a financially motivated intrusion set we designate GLASS HERON. The group targeted at least nine mid-sized logistics and freight-forwarding companies in Spain, France and Portugal. Its objective was business email compromise (BEC): gaining access to mailboxes of finance and operations staff, monitoring ongoing shipments and invoices, and redirecting customer payments to attacker-controlled bank accounts.

Confirmed losses across the affected organisations exceed EUR 1.9 million. In three cases the fraud was detected only after the customer complained about a missing delivery release, between 11 and 26 days after the first fraudulent invoice.

## Initial Access

GLASS HERON obtained initial access through two vectors:

- **Adversary-in-the-middle phishing:** emails impersonating a shipping-document platform invited recipients to review a "bill of lading". The link led to a reverse-proxy phishing page that relayed the real login page, capturing both the password and the session cookie after the victim completed multi-factor authentication. This corresponds to MITRE ATT&CK T1557 (Adversary-in-the-Middle) and T1539 (Steal Web Session Cookie).
- **Valid accounts bought from initial access brokers:** in two cases the group logged in with credentials that had appeared months earlier in infostealer logs sold on underground markets (T1078, Valid Accounts). Neither account had MFA enforced.

## Post-Compromise Activity

Once inside a mailbox, the operators followed a consistent playbook:

1. **Mailbox reconnaissance:** searching for terms such as "invoice", "payment", "IBAN", "bank details" and "proforma" to identify active financial threads (T1114, Email Collection).
2. **Inbox rules:** creating rules that moved replies from targeted customers to the RSS Feeds or Archive folders and marked them as read, hiding the conversation from the legitimate user (T1564.008, Email Hiding Rules).
3. **Thread hijacking:** replying within genuine, ongoing email threads, using the compromised mailbox or a lookalike domain, to announce a "change of bank account" for an upcoming payment.
4. **Lookalike domains:** registering domains that differed from the victim's by a single character, such as `freight-iberia.example` instead of `freight-iberla.example`, to continue the conversation if the compromised account was locked.
5. **Persistence:** registering an additional MFA method and, in one case, granting consent to a malicious OAuth application with mailbox read permissions (T1098, Account Manipulation).

The operators were active mainly between 08:00 and 17:00 Central European Time on weekdays, consistent with a professional operation, and wrote fluent Spanish, French and Portuguese.

## Infrastructure

The group relied on residential proxy services to blend logins with legitimate traffic from the same country as the victim, which defeated simple impossible-travel detections. Phishing pages were hosted on short-lived cloud instances rotated every 48 to 72 hours.

## Indicators of Compromise

The following indicators were observed during the campaign. They are provided for retrospective hunting; most infrastructure has already been rotated.

| Type | Value | Notes |
|---|---|---|
| Domain | `bl-docs-review.example` | AiTM phishing page |
| Domain | `freight-iberia.example` | lookalike used for thread hijacking |
| IP | `203.0.113.47` | phishing infrastructure |
| IP | `198.51.100.212` | mailbox access via proxy |
| OAuth app name | `Mail Sync Assistant` | malicious consent grant |
| Email subject | `Updated banking details – urgent` | payment diversion lure |

## Detection Opportunities

Defenders can look for the following signals in their identity and email logs:

- Successful sign-ins immediately following a sign-in from an unfamiliar ASN, with the same session identifier reused from a different IP address.
- Creation of inbox rules that move messages to rarely used folders, particularly when the rule filters by financial keywords or specific external senders.
- New MFA methods registered shortly after a sign-in from a new device or location.
- Consent grants to recently created OAuth applications requesting `Mail.Read` or `Mail.ReadWrite` permissions.
- Outbound emails containing changes to bank account details sent within existing threads.

## Assessment

We assess with moderate confidence that GLASS HERON is a small, Europe-focused criminal group rather than a state-sponsored actor. Its success relies less on technical sophistication than on patience and a detailed understanding of the logistics payment cycle. We expect the group to continue targeting the sector and to expand to other European countries in the coming months.

## Recommendations

- Enforce phishing-resistant MFA (FIDO2 or passkeys) for finance and operations staff, and block legacy authentication protocols.
- Enable token protection or session binding where the identity provider supports it, to reduce the value of stolen session cookies.
- Restrict user consent to OAuth applications and require administrator approval.
- Alert on suspicious inbox rule creation and new MFA method registration.
- Require out-of-band verification, by phone using a number already on file, for any change of supplier or customer bank details.
- Brief finance and customer service teams on thread-hijacking techniques and lookalike domains.
