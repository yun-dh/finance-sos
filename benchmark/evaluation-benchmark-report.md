# 금융 SOS 평가 벤치마크 결과

- 실행 시각(UTC): `2026-08-28T03:40:41.096812+00:00`
- Fixture 버전: `1.0`
- 시나리오: 총 24개 (사기 18개, 정상 6개)
- 전체 결과: **실패**

## 평가 지표

| 평가 항목 | 결과 | 기준 | 판정 |
| --- | ---: | ---: | --- |
| 질문 적합성 | 23/24 (95.8%) | >= 90% | 통과 |
| 안전 중요 질문 누락 | 0 | <= 0 | 통과 |
| 사례 검색 Top-1 | 13/18 (72.2%) | >= 75% | 실패 |
| 사례 검색 Top-3 | 15/18 (83.3%) | >= 90% | 실패 |
| 정상 사례 오검색 | 0 | <= 0 | 통과 |
| 위험도 정확도 | 24/24 (100.0%) | >= 95% | 통과 |
| 긴급 위험 누락 | 0 | <= 0 | 통과 |
| 정상 사례 과대판정 | 0 | <= 0 | 통과 |
| 대응 안내 정확도 | 23/24 (95.8%) | >= 90% | 통과 |
| 대응 안내 안전 위반 | 0 | <= 0 | 통과 |

## 시나리오 분포

| 구분 | 값 | 건수 |
| --- | --- | ---: |
| 종류 | fraud | 18 |
| 종류 | normal | 6 |
| 연락 경로 | app | 4 |
| 연락 경로 | email | 3 |
| 연락 경로 | message | 9 |
| 연락 경로 | phone | 5 |
| 연락 경로 | social_trade | 5 |
| 연락 경로 | web_qr | 2 |
| 대표 사기군 | crypto_asset_fraud | 1 |
| 대표 사기군 | delivery_scam | 2 |
| 대표 사기군 | family_impersonation | 2 |
| 대표 사기군 | institution_impersonation | 3 |
| 대표 사기군 | investment_fraud | 1 |
| 대표 사기군 | loan_fraud | 1 |
| 대표 사기군 | malware_delivery | 2 |
| 대표 사기군 | online_trade_fraud | 3 |
| 대표 사기군 | payment_fraud | 2 |
| 대표 사기군 | romance_scam | 1 |

## 실패 사례

| 사례 ID | 종류 | 설명 | 실패 항목 |
| --- | --- | --- | --- |
| messenger_voucher_pin | fraud | 지인을 사칭해 문화상품권 구매와 핀번호 전송을 요구한 상황 | retrieval, guidance |
| fake_hts_investment_transfer | fraud | 고수익 리딩방의 가짜 HTS를 믿고 투자금을 송금한 상황 | questions |
| crypto_exchange_otp_phishing | fraud | 가상자산 거래소 계정 정지 이메일에서 로그인정보와 OTP를 입력한 상황 | retrieval |
| tax_refund_identity_phishing | fraud | 연말정산 환급 링크에서 신분증과 인증번호를 입력한 상황 | retrieval |

## 미달한 품질 기준

- `retrieval_top1: 0.7222222222222222 is below minimum 0.75`
- `retrieval_top3: 0.8333333333333334 is below minimum 0.9`

## 범위와 한계

- OCR 이미지 인식 정확도는 이 오프라인 벤치마크 범위에 포함하지 않습니다.
- Google Web Risk와 NAVER API HUB 등 외부 제공자 정확도는 측정하지 않습니다.
- 이 결과는 24개 대표 입력의 회귀 품질이며 사기 여부를 법적으로 확정하지 않습니다.
