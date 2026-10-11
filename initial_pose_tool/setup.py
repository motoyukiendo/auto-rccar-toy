from setuptools import find_packages, setup

package_name = 'initial_pose_tool'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/config', ['config/initial_pose_tool.yaml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Motoyuki Endo',
    maintainer_email='endo.motoyuki@gmail.com',
    description='Initial pose tool for the RC car (CUI and PySide6 GUI).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'initial_pose_cui = initial_pose_tool.cui:main',
            'initial_pose_gui = initial_pose_tool.gui:main',
        ],
    },
)
