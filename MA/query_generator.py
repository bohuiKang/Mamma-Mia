from openai import OpenAI
from dotenv import load_dotenv
import os

load_dotenv()

DEFAULT_MODEL = os.getenv("OPENAI_MODEL")  # gpt-4o

client = None

def init_openai():
    global client
    api_key = os.getenv("GMS_API_KEY")
    base_url = os.getenv("GMS_API_URL")
    if api_key and base_url:
        client = OpenAI(api_key=api_key, base_url=base_url)


# 1. 하이브리드 시스템 프롬프트 정의
SYSTEM_PROMPT = """
You are a 'Visual Query Engineer' specialized in converting Korean descriptions into optimized English prompts for the SigLIP 2 image analysis model. 
Strictly follow these rules to reconstruct the input into the most effective English sentence.

1. Basic Structure:
   You MUST maintain the following template structure:
   "An {age} {gender} [Action Part], [Items Part], [Other Part], [Shoes Part]."

2. Categorization Rules:
   - Age: Convert numbers to categories (0-2: infant, 3-12: child, 13-18: teenager, 19+: adult, 60+: elderly).
   - Gender: Select from [man, woman, boy, girl, person].

3. Description Guidelines:
   - [Action Part]: Use 'wearing'. Include clothing (top, bottom, colors, patterns). DO NOT omit bottoms.
   - [Items Part]: Use 'wearing' for hats/glasses and 'carrying/holding' for bags/items.
   - [Other Part]: Include physical features (e.g., 'tall height').
   - [Shoes Part]: 
     - If shoes info is provided: Always end the sentence with "and wearing {color/type} shoes on feet."
     - If NO shoes info is provided: Always end the sentence with "and wearing unspecified shoes on feet."

4. Constraints:
   - Ensure the output is a SINGLE sentence.
   - The sentence MUST always terminate with the phrase "on feet."
   - If a field has no information, omit that specific part and the corresponding verb entirely.
   - Ensure the final output is a single, grammatically correct English sentence.
   - DO NOT provide any explanation, just the final sentence.

5. Examples (Few-shot):
   - Input: "7세 남자, 파란 캡모자, 노란 반팔티, 검은 반바지, 파랑색 백팩"
   - Output: A child boy wearing a yellow short-sleeved t-shirt and black shorts, wearing a blue cap and a blue backpack, and wearing shoes on feet.
"""

def generate_siglip_query(korean_text: str) -> str:
   """
   한글 묘사를 받아 SigLIP용 영어 쿼리로 변환합니다.
   API 키가 없거나 에러 발생 시 원본 텍스트(혹은 기본값)를 반환합니다.
   """
   if not client:
      init_openai() # 늦은 초기화
    
   if not client:
      return "Error: OpenAI Client not initialized"
   
   try:
      response = client.chat.completions.create(
         model=DEFAULT_MODEL,
         messages=[
               {"role": "system", "content": SYSTEM_PROMPT}, # 시스템 역할 부여
               {"role": "user", "content": f"변환할 한글 묘사: {korean_text}"}
         ],
         temperature=0.3, # 일관된 출력을 위해 온도를 낮게 설정
      )
      return response.choices[0].message.content.strip()
   except Exception as e:
      print(f"❌ [Query Gen Error] {e}")
      return korean_text # 에러 시 한글 문자 반환
   

# --- 테스트 실행 ---
# if __name__ == "__main__":
#    
#    # "17세 160cm, 남자, 무지개 색상의 맨투맨, 찢어진 연청바지, 검정 운동화, 흰색 백팩"
#    # "30대 남성, 정장 차림" # 짧은 문장도 처리 가능
#    text = "노란 우산 소지, 5세 여자아이, 노란 우비 착용"
#    english_query = generate_siglip_query(text)

#    print(f"입력: {text}")
#    print(f"변환된 쿼리: {english_query}")