"""Illustration only. Re-run in an environment with scikit-learn installed."""
import json
import platform
import sklearn
from sklearn.datasets import load_iris
from sklearn.dummy import DummyClassifier
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

data=load_iris()
xtrain,xtest,ytrain,ytest=train_test_split(data.data,data.target,stratify=data.target,
                                          test_size=0.2,random_state=29)
runs=[]
for label,model in [('tree',DecisionTreeClassifier(max_depth=3,random_state=11)),
                    ('majority',DummyClassifier(strategy='most_frequent'))]:
    model.fit(xtrain,ytrain)
    score=balanced_accuracy_score(ytest,model.predict(xtest))
    runs.append(dict(run=label,phase='test',metric='balanced accuracy',score=round(score,4)))
log=dict(data='scikit-learn bundled Iris',version=sklearn.__version__,python=platform.python_version(),
         rows=len(data.target),train=len(ytrain),test=len(ytest),split_seed=29,tree_seed=11,depth=3,
         repeats=1,split='stratified random holdout',runs=runs)
print(json.dumps(log,indent=2))
