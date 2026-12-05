# yemaya-make

The C/C++ build master (`Make/`) for yemaya.

`pip install yemaya` installs this package automatically: it ships the master
(`Makefile`, `setup`, `setup.bat`, `include/declare.h`) so the `c-master`
adapter can recover it into every build scratch. A workspace never carries its
own `Make/` copy.

The full contract is documented in
[`yemaya_make/Make/README.md`](yemaya_make/Make/README.md).

Versioning: this package evolves independently of yemaya; yemaya declares a
compatible range (`yemaya-make>=0.1.0`).
