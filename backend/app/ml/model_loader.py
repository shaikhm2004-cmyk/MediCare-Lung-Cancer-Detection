"""Load the repository's EfficientNet-B0 four-class checkpoint."""
import os
import torch
from torchvision import models
from torch import nn
from app.config import settings

LABELS = ['adenocarcinoma', 'large_cell_carcinoma', 'normal', 'squamous_cell_carcinoma']
_model = None

def load_model():
    global _model
    if _model is not None:
        return _model
    path = os.path.abspath(settings.MODEL_PATH)
    if not os.path.isfile(path):
        raise FileNotFoundError(f'Model weights not found: {path}')
    model = models.efficientnet_b0(weights=None)
    model.classifier[1] = nn.Linear(model.classifier[1].in_features, len(LABELS))
    state = torch.load(path, map_location='cpu', weights_only=True)
    model.load_state_dict(state)
    model.eval()
    _model = model
    return _model
