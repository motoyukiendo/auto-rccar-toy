#!/bin/bash

CURRENT_DIR=`pwd`

cd `dirname $0`
SCRIPTS_DIR=`pwd`
DIR=`dirname ${SCRIPTS_DIR}`

MODEL=$1

cd ${SCRIPTS_DIR}/${MODEL}
xacro ${MODEL}.urdf.xacro > ${MODEL}.urdf
gz sdf -p ${MODEL}.urdf > ${MODEL}.sdf

cd ${DIR}
mv ./urdf/${MODEL}/${MODEL}.sdf ./models/${MODEL}/${MODEL}.sdf
