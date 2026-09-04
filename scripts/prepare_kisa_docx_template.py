from pathlib import Path
from docx import Document


SOURCE = Path('/Users/yun/Downloads/[양식] 개인정보침해 신고서 (1).docx')
OUTPUT = Path('frontend/public/forms/kisa-privacy-complaint-template.docx')


def set_cell(table, row: int, column: int, text: str) -> None:
    cell = table.cell(row, column)
    cell.text = text


document = Document(SOURCE)
form = document.tables[0]
set_cell(form, 0, 3, '{complainantName}')
set_cell(form, 0, 5, '{delegateName}')
set_cell(form, 1, 3, '{complainantPhone}')
set_cell(form, 1, 5, '{complainantEmail}')
set_cell(form, 2, 3, '{respondentName}')
set_cell(form, 2, 5, '{respondentRepresentative}')
set_cell(form, 3, 3, '{respondentPhone}')
set_cell(form, 3, 5, '{respondentEmail}')
set_cell(
    form,
    4,
    1,
    '신고 사유(6하원칙에 입각하여 구체적으로 기재)\n'
    '1. 신고하시는 내용과 관련된 피신고인은 누구인가요?\n{who}\n'
    '2. 언제 발생한 일인가요?\n{when}\n'
    '3. 어디서 발생한 일인가요?\n{where}\n'
    '4. 무슨 권리나 이익을 침해받았나요?\n{harm}\n'
    '5. 피신고인에게 어떻게 요구하였나요?\n{request}\n'
    '6. 신고하게 된 경위는 무엇인가요?\n{reason}\n'
    '※ 증빙자료는 별도 첨부',
)
set_cell(form, 5, 1, '피신고인의 대응 또는 조치\n{respondentResponse}')
set_cell(
    form,
    6,
    2,
    '[{priorMark}] 동일한 내용을 신고(신청)한 사실 있음\n'
    '신고(신청)기관: {priorInstitution}    신고(신청)일: {priorDate}\n'
    '조치결과: {priorResult}',
)

document.paragraphs[3].text = '{year}년  {month}월  {day}일'
document.paragraphs[4].text = '신고인  {signatureName}  (서명 또는 인)'

delegation = document.tables[1]
set_cell(delegation, 0, 2, '{delegateName}')
set_cell(delegation, 0, 4, '{delegatePhone}')
set_cell(delegation, 1, 2, '{delegateBirth}')
set_cell(delegation, 1, 4, '{delegateRelation}')
set_cell(delegation, 2, 2, '{delegateAddress}')
set_cell(delegation, 3, 2, '{complainantName}')
set_cell(delegation, 3, 4, '{complainantPhone}')
document.paragraphs[12].text = '「개인정보보호법」제62조제1항에 따른 신고를 위의 {delegateName}에게 위임합니다.'
document.paragraphs[13].text = '{year}년  {month}월  {day}일'
document.paragraphs[14].text = '위임자  {complainantName}  (서명 또는 인)'

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
document.save(OUTPUT)
