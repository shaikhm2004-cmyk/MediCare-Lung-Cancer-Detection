"""Optional prediction router kept for modular integrations."""
from fastapi import APIRouter, File, HTTPException, UploadFile
from app.services.lung_prediction_service import predict_bytes

router = APIRouter()

@router.post('/predict-lung-cancer')
async def predict_route(file: UploadFile = File(...)):
    if not file.content_type or not file.content_type.startswith('image/'):
        raise HTTPException(415, 'Upload an image file.')
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, 'Image must be 10 MB or smaller.')
    try:
        return predict_bytes(content, explain=True)
    except Exception as exc:
        raise HTTPException(400, f'Unable to process image: {exc}')
