#!/bin/bash

WORKSPACE=~/rccar_ws
INSTALL_RTKLIB=OFF
while getopts w:r- OPT
do
    if [ ${OPT} = w ]
    then
        WORKSPACE=${OPTARG}
    elif [ ${OPT} = r ]
    then
        INSTALL_RTKLIB=ON
    else
        break
    fi
done
shift `expr ${OPTIND} - 1`

CURRENT_DIR=`pwd`

cd `dirname $0`
SCRIPTS_DIR=`pwd`
DIR=`dirname ${SCRIPTS_DIR}`
echo ${DIR}

cd ${CURRENT_DIR}
mkdir -p ${WORKSPACE}/src
cd ${WORKSPACE}
WORKSPACE=`pwd`
echo ${WORKSPACE}

vcs import --recursive src < ${SCRIPTS_DIR}/rccar.repos

cd ${WORKSPACE}/src

# auto-rccar-toy
cp -rf ${DIR} ${WORKSPACE}/src/auto-rccar-toy

# map extract
unzip ${WORKSPACE}/src/auto-rccar-toy/rccar_navigation2/map/empty.zip -d ${WORKSPACE}/src/auto-rccar-toy/rccar_navigation2/map/
unzip ${WORKSPACE}/src/auto-rccar-toy/rccar_navigation2/map/smalltown.zip -d ${WORKSPACE}/src/auto-rccar-toy/rccar_navigation2/map/
unzip ${WORKSPACE}/src/auto-rccar-toy/rccar_navigation2/map/cafe.zip -d ${WORKSPACE}/src/auto-rccar-toy/rccar_navigation2/map/
rm -rf ${WORKSPACE}/src/auto-rccar-toy/rccar_navigation2/map/*.zip

# update-src
cp -rf ${SCRIPTS_DIR}/update-src/livox_ros_driver2 ${WORKSPACE}/src
rm -rf ${WORKSPACE}/src/auto-rccar-toy/scripts/update-src

# not support gazebo-ros-pkgs
if [ $(uname -m) != "x86_64" ]
then
    rm -rf ${WORKSPACE}/src/navigation2/nav2_system_tests
fi

# build
cd ${WORKSPACE}
# rosdep update
# rosdep install -y --from-paths ./src --ignore-src
colcon build --symlink-install
# colcon build --symlink-install --parallel-workers 1

# RTKLIB
if [ ${INSTALL_RTKLIB} = ON ]
then
    cd ~/
    git clone -b rtklib_2.4.3 'https://github.com/tomojitakasu/RTKLIB.git'
    cd ~/RTKLIB/lib/iers/gcc/
    make
    cd ~/RTKLIB/app/consapp
    make

    cp -f ${SCRIPTS_DIR}/rtklib-str2str.sh ${WORKSPACE}
fi
