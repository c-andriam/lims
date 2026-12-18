# -*- coding: utf-8 -*-
from setuptools import find_packages, setup

version = "1.2.0"

long_description = (
    "Add-on SENAITE pour Trimeta Group.\n\n"
    "Ajoute au type Sample les champs des sections Reception et "
    "Analyse, un magasin de suggestions partagees pour les champs "
    "libres, et les index de catalogue permettant de les afficher, "
    "trier et rechercher dans les listings."
)

setup(
    name="senaite.trimeta.samplefields",
    version=version,
    description="Champs personnalises Reception/Analyse pour SENAITE LIMS "
                "- Trimeta Group",
    long_description=long_description,
    classifiers=[
        "Environment :: Web Environment",
        "Framework :: Plone",
        "Framework :: Zope2",
        "Programming Language :: Python",
        # L'image senaite/senaite:v2.6.0 deployee tourne en Python 2.7
        # (eggs cp27mu). Le code doit rester compatible avec les deux.
        "Programming Language :: Python :: 2.7",
        "Programming Language :: Python :: 3",
    ],
    keywords="senaite lims trimeta samplefields",
    author="candriam",
    # url="https://github.com/candriam/senaite.trimeta.samplefields",
    license="GPL-2.0",
    packages=find_packages(exclude=["ez_setup"]),
    namespace_packages=["senaite", "senaite.trimeta"],
    include_package_data=True,
    zip_safe=False,
    install_requires=[
        "setuptools",
        "senaite.core",
        "openpyxl>=2.6.4",
        "lxml",
        "archetypes.schemaextender",
        # Fournit les indexeurs nommes. Deja present dans tout site
        # Plone, mais declare ici car l'add-on ne peut pas s'en passer.
        "plone.indexer",
        # Last series supporting the Python 2.7 runtime; use matrix only.
        "qrcode==6.1",
    ],
    extras_require={
        "test": [
            "Products.PloneTestCase",
            "plone.app.testing",
            "senaite.core[test]",
        ],
    },
    entry_points="""
    [z3c.autoinclude.plugin]
    target = plone
    """,
)
