from glob import glob

from setuptools import find_packages, setup

package_name = 'route_publisher'

setup(
    name=package_name,
    version='0.2.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/config', ['config/route_publisher.yaml']),
        ('share/' + package_name + '/route', glob('route/*.csv')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Motoyuki Endo',
    maintainer_email='endo.motoyuki@gmail.com',
    description='Route publisher for Nav2 (CUI and PySide6 GUI).',
    license='MIT',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'route_publisher_cui = route_publisher.cui:main',
            'route_publisher_gui = route_publisher.gui:main',
        ],
    },
)
