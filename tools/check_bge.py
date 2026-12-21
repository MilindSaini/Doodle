"""Explicit, local-only BGE smoke test."""
import argparse
from companion.bge_worker import check, Unavailable, REV


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--synthetic',action='store_true',required=True)
    parser.parse_args()
    try:
        result=check()
    except Unavailable as error:
        print(error)
        return 1
    print('BGE ready',REV,'CPU · 384 dimensions · fictional scores',result['query'])
    return 0


if __name__=='__main__':
    raise SystemExit(main())
