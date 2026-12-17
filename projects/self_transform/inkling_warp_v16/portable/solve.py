"""Solve the same frozen strictly convex dual via independent active-set least squares."""
import numpy as np
from scipy.optimize import nnls
from rows import D, floats, words, check
from compile_row import Full


def teach(X,labels,yes,no):
    check(0<len(labels)<=16 and X.shape==(len(labels),D) and set(labels)<=set('01'))
    y=np.array([1. if label=='1' else -1. for label in labels])
    signed=y[:,None]*X
    start=floats(yes).astype('f8')
    margin=8.-signed@(start-floats(no))
    K=signed@signed.T
    K+=.05*np.diag(K).mean()*np.eye(len(y))
    L=np.linalg.cholesky(K)
    # L L.T = K, L b = margin. The two quadratic objectives differ by a constant.
    a,_=nnls(L.T,np.linalg.solve(L,margin),maxiter=2048)
    delta=signed.T@a
    residual=K@a-margin
    check(np.min(a)>=0 and np.min(residual)>-1.e-9 and np.max(abs(residual*a))<1.e-10)
    check(np.max(np.abs(np.maximum(0.,a-residual/np.diag(K))-a))<1.e-12)
    check(np.allclose((a[:,None]*signed).sum(axis=0),delta,atol=1.e-12,rtol=1.e-12))
    return Full(words(start+delta),delta,len(labels),None,int((a>0).sum()),float(delta@delta))
