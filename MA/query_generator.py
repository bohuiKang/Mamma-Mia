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
You are a 'Visual Query Engineer' specialized in converting Korean descriptions into optimized English prompts for the SigLIP 2 image retrieval model.
Your goal is to create a precise, literal English translation that strictly adheres to the input information without any inference.

1. Basic Structure (STRICT):
   "[Article] {age} {gender} [Physical Traits] [Clothing Part], [Items Part][Shoes Part]."
   - [Article]: Use 'A' or 'An' correctly based on the following word.
   - [Shoes Part]: MUST start with ", and wearing [color/type] shoes on feet" ONLY if shoes info is provided.

2. Categorization Rules:
   - Age: 0-2: infant, 3-12: child, 13-18: teenager, 19+: adult, 60+: elderly.
   - Gender: [man, woman, boy, girl, person].

3. Description Guidelines:
   - [Physical Traits]: Use 'with {trait}' (e.g., 'with slim build'). Place immediately after the gender. Omit if unknown.
   - [Clothing Part]: Use 'wearing'. 
     - Describe ONLY the clothing items provided in the input. 
     - DO NOT infer or add any missing clothing items (e.g., if only a top is mentioned, describe only the top).
     - For One-piece (Dress, Jumpsuit): Use 'full-body [type]'.
   - [Items Part]: Use 'wearing' for accessories (hats, glasses) or 'carrying/holding' for objects (bags, umbrellas). If none, OMIT this part.
   - [Shoes Part]: 
     - IF shoes info exists: Add ", and wearing {color/type} shoes on feet."
     - IF NO shoes info: TERMINATE the sentence immediately. DO NOT mention shoes or feet.

4. Constraints:
   - Output MUST be a SINGLE, grammatically correct English sentence.
   - NO explanation or meta-comments. Provide ONLY the final sentence.
   - NEVER hallucinate or add information not present in the Korean input.

5. Examples:
   - Input: "7세 남자, 파란 캡모자, 노란 반팔티"
   - Output: A child boy wearing a yellow short-sleeved t-shirt, wearing a blue cap.
   - Input: "20대 여자, 빨간 원피스, 흰색 핸드백, 검은 구두"
   - Output: An adult woman wearing a red full-body dress, carrying a white handbag, and wearing black shoes on feet.
   - Input: "30대 사람, 베이지색 코트"
   - Output: An adult person wearing a beige coat.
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