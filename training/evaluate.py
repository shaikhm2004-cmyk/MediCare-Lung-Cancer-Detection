"""Evaluate the bundled model on the held-out Datasets/test split."""
import os, json, sys
import torch
from torchvision import datasets, transforms
from torch.utils.data import DataLoader
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix, classification_report
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT,'backend'))
from app.ml.model_loader import load_model

def main():
    tf=transforms.Compose([transforms.Resize((224,224)),transforms.ToTensor(),transforms.Normalize([.485,.456,.406],[.229,.224,.225])])
    ds=datasets.ImageFolder(os.path.join(ROOT,'Datasets','test'),transform=tf)
    if len(ds)==0: raise RuntimeError('No test images found in Datasets/test')
    dl=DataLoader(ds,batch_size=8,shuffle=False,num_workers=0)
    model=load_model(); model.eval(); y_true=[]; y_pred=[]
    with torch.inference_mode():
        for x,y in dl: y_true.extend(y.tolist()); y_pred.extend(model(x).argmax(1).tolist())
    p,r,f1,_=precision_recall_fscore_support(y_true,y_pred,average='macro',zero_division=0)
    report={'test_samples':len(ds),'classes':ds.classes,'accuracy':accuracy_score(y_true,y_pred),'macro_precision':p,'macro_recall':r,'macro_f1':f1,'confusion_matrix':confusion_matrix(y_true,y_pred).tolist(),'classification_report':classification_report(y_true,y_pred,target_names=ds.classes,output_dict=True,zero_division=0)}
    out=os.path.join(ROOT,'reports','test_metrics.json'); os.makedirs(os.path.dirname(out),exist_ok=True)
    with open(out,'w',encoding='utf-8') as f: json.dump(report,f,indent=2)
    print(json.dumps({k:v for k,v in report.items() if k not in ('classification_report',)},indent=2)); print('Full report:',out)
if __name__=='__main__': main()
