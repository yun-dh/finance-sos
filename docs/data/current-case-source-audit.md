# Current 40-case source audit

Audit date: 2026-08-26  
Scope: the 40 case records that existed before the submission-catalog expansion.

## Acceptance rule

A record is **verified** only when the accessible official source text directly supports at least three of its observable elements: contact channel, impersonated entity, lure, requested action, attack technique, payment method, or harm flow. A page title, category label, search-result excerpt, or an inaccessible card-image attachment is not enough to verify a detailed flow.

`Needs rewrite` means the official page is legitimate, but the current record combines details that the visible original text presents as separate patterns or does not state. `Needs source replacement` means the visible original does not support the current record. `Attachment review required` means the official page is an image/card source whose underlying text was not accessible during this audit; the record must not be treated as verified until the primary attachment itself is read.

## Source-level findings

| Source URL | Official page and date confirmed | Result | Reason from accessible original text |
| --- | --- | --- | --- |
| [ECRM cybercrime classification](https://ecrm.police.go.kr/minwon/crs/quick/cyber1) | 경찰청 ECRM, date not displayed | verified | Defines direct-trade fraud as a false goods listing and price taking; defines shopping-mall fraud as a false mall opened to take payment. |
| [FSC crypto-asset phishing response](https://www.fsc.go.kr/edu/news/86527?curPage=3&srchCtgry=&srchKey=&srchText=) | 금융위원회, 2026-03-13 | verified | States direct theft of victims' crypto assets and conversion of stolen cash into crypto for laundering. |
| [FSC phishing prevention ten rules](https://www.fsc.go.kr/po010103/86250?curPage=1&srchBeginDt=&srchCtgry=&srchEndDt=&srchKey=&srchText=) | 금융위원회, 2026-02-10 | rewrite needed | The original gives detailed, separate examples for investigation-call isolation, AI-child-kidnapping, loan repayment to another account, advance deposit, malicious-app installation, court-mail, and card-delivery patterns. Several current records use different or combined flows. |
| [KISA smishing/quishing response](https://www.kisa.or.kr/1020601) | 한국인터넷진흥원, 2025-04-28 | mixed | Directly states impersonated everyday text such as delivery notices and QR-code quishing leading to malicious-app infection and personal-data leakage. It does not state the current parking-fine, recruitment-file, or mobile-delivery-app variants. |
| [Police voice-phishing reconstruction](https://www.police.go.kr/user/bbs/BD_selectBbs.do?q_bbsCode=1002&q_bbscttSn=1B000001120299000) | 경찰청, 2018-05-23 | verified | Directly describes government-impersonation isolation, asset-protection/"national safe account" transfer or cash handoff, and low-rate-loan impersonation that requests repayment to a specified account and additional deposits. |
| [FSC 2023 new phishing patterns](https://www.fsc.go.kr/po010101/80401?curPage=6&srchCtgry=1&srchKey=&srchText=) | 금융위원회, 2023-07-13 | mixed | The official PDF attachment was read. It directly documents card-company ARS password theft, overseas-payment-message malicious-app installation, family-kidnapping gift-card PIN/bank-transfer demands, YouTube/Kakao bank impersonation, delivery/government-support phishing, and wedding/birthday malicious-app links. It does not support the current loan, insurance-refund, tax-refund, or institution-gift-card variants. |
| [FSC phishing-prevention webtoon](https://www.fsc.go.kr/no040104?cnId=1349&curPage=12&pastPage=12&srchKey=&srchText=) | 금융위원회, 2022-09-13 | attachment review required | Visible text only lists family/friend impersonation, call interception, institution impersonation, and event-link clicking. The three current detailed records require the webtoon attachment to be reviewed. |
| [Police counterfeit-mail card](https://www.police.go.kr/user/bbs/BD_selectBbs.do?q_bbsCode=1007&q_bbscttSn=20230831175858950) | 경찰청, 2023-08-31 | mixed | Accessible official card captions directly describe counterfeit public-agency mail, contact-number inducement, prosecutor impersonation, link/app installation, and demands for cash, gift cards, or crypto. They do not describe the current SIM-swap/loan record. |
| [Police illegal investment-reading-room card](https://www.police.go.kr/user/bbs/BD_selectBbs.do?q_bbsCode=1007&q_bbscttSn=20231030181156992) | 경찰청, 2023-10-30 | verified | Accessible official card captions state phone/SNS investment solicitation, open-chat inducement, false information, fake HTS screens, and investment-money fraud. |
| [Police investment-reading-room card](https://www.police.go.kr/user/bbs/BD_selectBbs.do?q_bbsCode=1007&q_bbscttSn=20240513142124598) | 경찰청, 2024-05-13 | mixed | Captions directly state fake HTS with fictitious returns and disappearance on withdrawal; forged FSC/FSS documents and famous-person/investment-company impersonation used for crypto loss-compensation solicitation; and identity-document collection followed by online loans. They do not state romance, ticket resale, buyer-phishing, or a withdrawal-fee demand. |
| [Police integrated-response results card](https://www.police.go.kr/user/bbs/BD_selectBbs.do?q_bbsCode=1007&q_bbscttSn=20260402132206882) | 경찰청, 2026-04-02 | mixed | Captions reconstruct a prosecutor-impersonation case involving secrecy and fear, but do not state the current transfer, fake-warrant/video-call, or cash-pickup details. |

## Case-level decision

| Decision | Case IDs | Reason |
| --- | --- | --- |
| Keep as verified | `police_direct_trade_001`, `police_shopping_mall_001` | ECRM's direct-trade and shopping-mall definitions support the current transaction flows. |
| Keep as verified | `fsc_crypto_asset_001` | The FSC text directly states both current alternatives: direct crypto theft and cash converted to crypto for laundering. |
| Keep as verified | `kisa_smishing_delivery_001`, `kisa_quishing_qr_001` | KISA directly identifies delivery-style messages and QR-code quishing leading to malicious apps and personal-data leakage. |
| Keep as verified | `police_government_impersonation_001`, `police_loan_impersonation_001` | The police reconstruction directly supplies the recorded government-impersonation and loan-repayment/extra-deposit flows. |
| Keep as verified | `fsc_card_company_password_001`, `fsc_family_kidnapping_001`, `fsc_wedding_birthday_001`, `fsc_finance_channel_impersonation_001`, `fsc_delivery_policy_001` | The official FSC PDF directly describes their card-password, family-kidnapping, invitation-link, bank-channel, and delivery/government-policy flows. |
| Keep as verified | `police_malicious_app_001` | The official police card directly describes counterfeit mail, prosecutor impersonation, link/app installation, and cash/gift-card/crypto demands. |
| Keep as verified | `police_investment_openchat_hts_001` | The official police card directly describes investment solicitation, open-chat inducement, false information, fake HTS screens, and investment-money fraud. |
| Keep as verified | `police_investment_fake_document_001`, `police_investment_id_loan_001` | The official police card directly describes forged FSC/FSS documents with loss-compensation crypto solicitation and identity-document collection followed by online loans. |
| Rewrite to source | `fsc_safety_account_001` | The FSC 2026 text supports institution impersonation and call isolation, but does not state this record's safe-account transfer flow. |
| Rewrite to source | `fsc_loan_fee_001` | The source separately describes third-party repayment and advance-deposit patterns; the current single flow merges them. |
| Rewrite to source | `fsc_family_impersonation_001` | The source describes AI-altered child voice, kidnapping pretext, and transfer demand rather than a generic family-messenger secrecy flow. |
| Rewrite to source | `fsc_overseas_payment_smishing_001` | The FSC PDF states overseas-payment message or call → malicious-app installation → remote-control/identity theft; the current record instead ends with a generic card-information-input flow. |
| Rewrite to source | `police_investment_loss_recovery_001`, `police_fake_hts_withdrawal_fee_001`, `police_investigator_secrecy_transfer_001` | The police originals support loss-compensation targeting, fake HTS with disappearance on withdrawal, and prosecutor secrecy/fear respectively, but not the current extra-demand, withdrawal-fee, or transfer details. |
| Needs source replacement | `kisa_parking_fine_quishing_001`, `kisa_recruitment_malicious_file_001`, `kisa_mobile_delivery_app_001` | The KISA page does not directly state these variants. |
| Needs source replacement | `fsc_loan_refinance_fee_001`, `fsc_loan_repayment_account_001`, `fsc_gift_card_pin_001`, `fsc_insurance_refund_phishing_001`, `fsc_tax_refund_smishing_001` | The FSC PDF does not support these current records under this source URL. Loan variants can be rebuilt from the FSC 2026 source; the others need distinct official sources. |
| Attachment review required | `fsc_family_credit_card_001`, `fsc_phone_hijacking_001`, `fsc_fake_payment_remote_001` | The visible webtoon text is category-level, not evidence for these detailed flows. |
| Needs source replacement | `police_sim_swap_loan_001`, `police_messenger_romance_crypto_001`, `police_ticket_resale_offplatform_001`, `police_delivery_buyer_phishing_001`, `police_fake_warrant_video_call_001`, `police_cash_pickup_financial_impersonation_001` | The attached official police cards do not state these current variants. |

## Remediation order before expansion

1. Keep the seven verified records unchanged.
2. Rewrite the three FSC 2026 records using only its explicitly stated flows.
3. Read each official PDF/card attachment. If it directly supports the record, mark it verified and record the evidence summary; otherwise replace the source or retire the record.
4. Replace the three KISA records that are not supported by the current KISA page.
5. Only after this baseline passes source validation, start adding new cases. Every new source will be entered in the provenance manifest before its case JSON is written.
