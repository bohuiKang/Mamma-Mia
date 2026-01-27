'''작동 안되는 코드 => 해당 데이터 셋은 kaggle에서 가져옴.'''

import torchreid

# 아래 코드를 실행하면 지정된 'data' 폴더에 Market-1501을 자동으로 다운로드하고 압축을 풉니다.
datamanager = torchreid.data.ImageDataManager(
    root='../../data',  # 상위-상위 폴더의 data를 지칭
    sources='market1501',
    targets='market1501',
    height=256,
    width=128,
    batch_size_train=32,
    batch_size_test=100,
    transforms=['random_flip', 'random_erase']
)