"""Inference and Grad-CAM for the bundled EfficientNet-B0 model."""
import base64, io
import numpy as np
import torch
from PIL import Image
from torchvision import transforms
from app.ml.model_loader import load_model, LABELS

PREPROCESS = transforms.Compose([
    transforms.Resize((224, 224)), transforms.ToTensor(),
    transforms.Normalize([0.485,0.456,0.406], [0.229,0.224,0.225])
])

def _prepare(image_bytes):
    image = Image.open(io.BytesIO(image_bytes)).convert('RGB')
    return image, PREPROCESS(image).unsqueeze(0)

def predict_bytes(image_bytes, explain=False):
    model = load_model()
    original, tensor = _prepare(image_bytes)
    with torch.inference_mode():
        logits = model(tensor)
        probs = torch.softmax(logits, dim=1)[0]
    index = int(torch.argmax(probs).item())
    result = {
        'prediction': LABELS[index],
        'confidence': round(float(probs[index].item() * 100), 2),
        'probabilities': {LABELS[i]: round(float(probs[i].item() * 100), 2) for i in range(len(LABELS))},
        'model': 'EfficientNet-B0',
        'disclaimer': 'Educational decision-support output only; not a medical diagnosis.'
    }
    if explain:
        result['gradcam'] = gradcam_base64(tensor, original, index)
    return result

def gradcam_base64(input_tensor, original_image, class_index):
    model = load_model()
    activations, gradients = {}, {}
    target = model.features[-1]
    def save_activation(_module, _inputs, output):
        activations['value'] = output
        output.register_hook(lambda grad: gradients.__setitem__('value', grad))
    h1 = target.register_forward_hook(save_activation)
    try:
        model.zero_grad(set_to_none=True)
        output = model(input_tensor)
        score = output[:, class_index].sum()
        score.backward()
        acts, grads = activations['value'], gradients['value']
        weights = grads.mean(dim=(2,3), keepdim=True)
        cam = torch.relu((weights * acts).sum(dim=1, keepdim=True))
        cam = torch.nn.functional.interpolate(cam, size=(224,224), mode='bilinear', align_corners=False)[0,0]
        cam = cam.detach().cpu().numpy()
        cam = (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)
        heat = Image.fromarray(np.uint8(cam * 255)).resize((224,224)).convert('RGBA')
        # Simple red/yellow heatmap overlay, encoded as PNG for the browser.
        arr = np.asarray(heat).copy()
        intensity = arr[:,:,0]
        arr[:,:,0] = 255
        arr[:,:,1] = np.clip(intensity * 0.75, 0, 190).astype('uint8')
        arr[:,:,2] = 0
        arr[:,:,3] = np.clip(intensity * 0.55, 0, 150).astype('uint8')
        overlay = Image.alpha_composite(original_image.resize((224,224)).convert('RGBA'), Image.fromarray(arr, 'RGBA')).convert('RGB')
        buf = io.BytesIO(); overlay.save(buf, format='PNG')
        return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')
    finally:
        h1.remove()
