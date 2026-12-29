"""Train EfficientNet-B0 with a deterministic validation transform and metrics."""
import os, json, argparse
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from torchvision import datasets, transforms, models
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix, classification_report

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEAN, STD = [0.485,0.456,0.406], [0.229,0.224,0.225]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--epochs', type=int, default=8)
    parser.add_argument('--batch-size', type=int, default=8)
    parser.add_argument('--lr', type=float, default=1e-4)
    parser.add_argument('--workers', type=int, default=0)
    args = parser.parse_args()
    train_tf = transforms.Compose([transforms.Resize((224,224)), transforms.RandomHorizontalFlip(), transforms.RandomRotation(8), transforms.ToTensor(), transforms.Normalize(MEAN, STD)])
    eval_tf = transforms.Compose([transforms.Resize((224,224)), transforms.ToTensor(), transforms.Normalize(MEAN, STD)])
    train_ds = datasets.ImageFolder(os.path.join(ROOT,'Datasets','train'), transform=train_tf)
    val_ds = datasets.ImageFolder(os.path.join(ROOT,'Datasets','validation'), transform=eval_tf)
    if train_ds.classes != val_ds.classes: raise RuntimeError('Train and validation class folders do not match.')
    train_dl = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, num_workers=args.workers)
    val_dl = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False, num_workers=args.workers)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT)
    model.classifier[1] = nn.Linear(model.classifier[1].in_features, len(train_ds.classes))
    model.to(device)
    criterion = nn.CrossEntropyLoss(); optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr)
    best_f1 = -1
    for epoch in range(args.epochs):
        model.train(); total_loss = 0
        for x,y in train_dl:
            x,y=x.to(device),y.to(device); optimizer.zero_grad(set_to_none=True)
            loss=criterion(model(x),y); loss.backward(); optimizer.step(); total_loss += loss.item()*len(y)
        model.eval(); truth=[]; pred=[]; val_loss=0
        with torch.no_grad():
            for x,y in val_dl:
                x,y=x.to(device),y.to(device); logits=model(x); val_loss += criterion(logits,y).item()*len(y)
                truth.extend(y.cpu().tolist()); pred.extend(logits.argmax(1).cpu().tolist())
        p,r,f1,_=precision_recall_fscore_support(truth,pred,average='macro',zero_division=0)
        print(f'Epoch {epoch+1}/{args.epochs} train_loss={total_loss/len(train_ds):.4f} val_loss={val_loss/len(val_ds):.4f} accuracy={accuracy_score(truth,pred):.4f} macro_f1={f1:.4f}')
        if f1 > best_f1:
            best_f1=f1; out=os.path.join(ROOT,'backend','models','lung_cancer_model.pth'); os.makedirs(os.path.dirname(out),exist_ok=True); torch.save(model.cpu().state_dict(),out); model.to(device)
    print('Best validation macro-F1:', round(best_f1,4))
    print('Saved best checkpoint to backend/models/lung_cancer_model.pth')

if __name__ == '__main__': main()
