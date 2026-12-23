import sys, numpy as np, warnings; warnings.filterwarnings('ignore')
import logging; logging.disable(logging.WARNING)
from basic_pitch.inference import predict, Model
from basic_pitch import ICASSP_2022_MODEL_PATH
import pathlib
mp = str(pathlib.Path(ICASSP_2022_MODEL_PATH).parent/'nmp.onnx')
model = Model(mp)
wav=sys.argv[1]; out=sys.argv[2]
mo, midi, notes = predict(wav, model, onset_threshold=float(sys.argv[3]) if len(sys.argv)>3 else 0.5, frame_threshold=float(sys.argv[4]) if len(sys.argv)>4 else 0.3, minimum_note_length=60, melodia_trick=True)
midi.write(out)
np.save(out+'.npy', np.array([(s,e,p,a) for s,e,p,a,_ in notes]))
print(len(notes),'notes')
