#!/bin/bash

WORKSPACE=~/rccar_ws
INSTALL_RTKLIB=OFF
SEQUENTIAL_BUILD=OFF
while getopts w:rs- OPT
do
    if [ ${OPT} = w ]
    then
        WORKSPACE=${OPTARG}
    elif [ ${OPT} = r ]
    then
        INSTALL_RTKLIB=ON
    elif [ ${OPT} = s ]
    then
        SEQUENTIAL_BUILD=ON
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

# install dependencies
# cd ${WORKSPACE}
# rosdep update
# rosdep install -y --from-paths ./src --ignore-src

# build
cd ${WORKSPACE}
if [ ${SEQUENTIAL_BUILD} = OFF ]
then
    colcon build --symlink-install
else
    MAKEFLAGS="-j1" CMAKE_BUILD_PARALLEL_LEVEL=1 colcon build --symlink-install --executor sequential
fi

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
