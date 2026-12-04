# ==============================================================================
# Fichier:                             Création:
#  Makefile                             01/05/2005
# ------------------------------------------------------------------------------
# Auteur:
#  Romain Légault                     Copyright (c) 2005-2026
# ------------------------------------------------------------------------------
# Objet:
#  Règles générales de compilation sous Linux et Windows
# ------------------------------------------------------------------------------
# Evolution:
#  14/11/2026: - On utilise une variable MANIFEST pour créer des headers publics
#                avec __TARGET__ et __OWNER__ calculés ici par hachage MD5.
#              - Les headers publics sont maintenant placés dans le répertoire
#                include/ de chaque projet. src/ est privé à chaque projet.
#              - Si la variable SRC n'est pas fournie, on recherche tous les
#                fichiers sources du répertoire src/.
#  16/11/2026: Les headers publics d'autres projets sont copiés dans les include/
#              depuis les src/ de ces projets si les headers nécessaires sont
#              absents. Le nettoyage automatique de make les supprime une fois
#              la production réalisée.
# ==============================================================================

# Outils de compilation et de construction
CC = gcc
LD = gcc
AR ?= ar

# Détection OS & Extensions
ifeq ($(OS),Windows_NT)
  MDLL = .dll
  MEXE = .exe
  MSYS = w
  RM = del /Q
  DIR_SEP = \\
  NEWLINE = .
  QUOTE = 
  MKDIR = powershell -NoProfile -Command "$$null = New-Item -ItemType Directory -Force -Path"
  CP = powershell -NoProfile -Command "Copy-Item -Force"
  CAT = type
else
  MDLL = .so
  MEXE = 
  MSYS = x
  RM = rm -rf
  DIR_SEP = /
  NEWLINE = 
  QUOTE = "
  MKDIR = mkdir -p
  CP = cp
  CAT = cat
  override CFLAGS += -fpic
endif

# Compagnon .a — requis UNIQUEMENT quand la DLL est nommee .so (branche POSIX
# sous MinGW). ld MinGW ne cherche PAS .so dans sa recherche -l<name>, alors
# que .dll (branche Windows natif) est trouve et lie directement (auto-import)
# SANS .a. On copie donc la DLL sous un nom .a (un PE nomme .a est accepte par
# ld) pour que -l<name> le resolve. No-op ailleurs : Linux natif (MAKE_PE_LIBS
# vide, defini par Make/setup sur detection de MinGW) et Windows natif (MDLL=.dll).
ifneq ($(and $(filter .so,$(MDLL)), $(MAKE_PE_LIBS)),)
  PE_LIB_COPY = @cp -f $@ $(patsubst %$(MDLL),%.a,$@)
else
  PE_LIB_COPY = @true
endif

# Architecture Registres (32/64 bits)
REGISTER_SIZE ?= 64
ifeq ($(filter $(REGISTER_SIZE),32 64),)
  $(error REGISTER_SIZE doit valoir 32 ou 64)
endif

# Configuration Debug / Release
DEBUG ?= no
ifeq ($(DEBUG),yes)
  override CFLAGS += -Wall -Wextra -g -D_DEBUG
  BIN_PATH = debug/bin
  TMP_PATH = debug/tmp
else
  override CFLAGS += -Wall -Wextra -ffunction-sections -fdata-sections -fvisibility=hidden -O2
  override LDFLAGS += -Wl,-s -Wl,--gc-sections
  BIN_PATH = bin
  TMP_PATH = tmp
endif

# Fonction d'exécution des commandes avec affichage unifié
define execute
  @echo $(QUOTE)$(1)$(1)$(1)$(1)$(1)$(1)$(1)$(1)$(QUOTE)
  @echo $(2)
  @echo $(QUOTE)$(1)$(1)$(1)$(1)$(1)$(1)$(1)$(1)$(QUOTE)
  @echo$(NEWLINE)
  $(4)
  @echo$(NEWLINE)
  @echo $(QUOTE)$(1) $(3)! $(1)$(QUOTE)
  @echo$(NEWLINE)
endef

# Déclaration des cibles FORCE pour forcer l'évaluation à chaque compilation parente et clean pour le nettoyage
.PHONY: FORCE clean

clean:
	$(call execute,*****,Nettoyage des binaires et librairies,Nettoyés,$(RM) $(subst /,$(DIR_SEP),$(BIN_PATH)/*$(REGISTER_SIZE)$(MEXE) $(BIN_PATH)/*$(REGISTER_SIZE)$(MSYS).a $(BIN_PATH)/*$(REGISTER_SIZE)$(MDLL)))

# ==============================================================================
# Règles de construction intermédiaires des manifestes et des fichiers source
# ==============================================================================

.PRECIOUS: include/%.h

# Génération cross-plateforme de l'en-tête public
ifeq ($(OS),Windows_NT)
  define generate_header
    @powershell -NoProfile -Command "$$up = '$*'.ToUpper(); \
      [System.IO.File]::WriteAllText('$@', \"#ifndef __PUBLIC_$${up}_H__`r`n#define __PUBLIC_$${up}_H__`r`n`r`n#pragma push_macro(`\"__PUBLIC__`\")`r`n`r`n#undef __OWNER__`r`n#define __OWNER__ $(TARGET_HASH)`r`n#include <declare.h>`r`n`r`n\"); \
      [System.IO.File]::AppendAllText('$@', [System.IO.File]::ReadAllText('$<')); \
      [System.IO.File]::AppendAllText('$@', \"`r`n`r`n#pragma pop_macro(`\"__PUBLIC__`\")`r`n`r`n#endif`r`n\")"
  endef
else
  define generate_header
  @echo "#ifndef __PUBLIC_$$(echo $* | tr '[:lower:]' '[:upper:]')_H__" > $@
  @echo "#define __PUBLIC_$$(echo $* | tr '[:lower:]' '[:upper:]')_H__" >> $@
  @echo "" >> $@
  @echo "#pragma push_macro(\"__PUBLIC__\")" >> $@
  @echo "" >> $@
  @echo "#undef __OWNER__" >> $@
  @echo "#define __OWNER__ $(TARGET_HASH)" >> $@
  @echo "#include <declare.h>" >> $@
  @echo "" >> $@
  @cat $< >> $@
  @echo "" >> $@
  @echo "#pragma pop_macro(\"__PUBLIC__\")" >> $@
  @echo "" >> $@
  @echo "#endif" >> $@
  endef
endif

# Règle d'automatisation du header public dans include/
$(addprefix include/,$(MANIFEST)): include/%.h: src/%.h
	@$(MKDIR) include
	$(call generate_header)
	@$(call execute,-----,Header public pour $*.h - OWNER $(TARGET_HASH),Généré,$(CAT) $(subst /,$(DIR_SEP),$@))

# Règle pour les headers extérieurs au projet local
#../%/include/%.h: ../%/src/%.h
#	@$(MKDIR) $(dir $@)
#	$(call execute,-----,Header externe $@ sans module source associé,Copié,cp $< $@)

# Règle générique universelle (un seul %) pour tout fichier .h requis
%.h:
	$(eval SRC_FILE := $(subst /include/,/src/,$@))
	$(if $(wildcard $(SRC_FILE)),,$(error Erreur fatale : header source introuvable ($(SRC_FILE)) pour la cible $@))
	@$(MKDIR) $(dir $@)
	$(call execute,-----,Header externe $@,Copié,$(CP) "$(SRC_FILE)" "$@")

# Compilation des sources C avec dépendance sur le header public généré dans include/
$(TMP_PATH)/%$(REGISTER_SIZE)$(MSYS).o: src/%.c $(wildcard src/%.h) $(addprefix include/,$(MANIFEST))
	@$(MKDIR) $(TMP_PATH)
	$(call execute,-----,Compilation $<,Compilé,$(CC) $(INC_PATH) $(CFLAGS) -m$(REGISTER_SIZE) -c $< -o $@)

# Règle de délégation universelle pour les bibliothèques externes
%/bin/lib%$(REGISTER_SIZE)$(MDLL) %/bin/lib%$(REGISTER_SIZE)$(MSYS).a: FORCE
	@$(MKDIR) $(dir $@)
	$(call execute,-----,Vérification et mise à jour de $@,Synchronisé,$(MAKE) -C $(patsubst %/bin/$(notdir $@), %, $@) $(basename $(notdir $@)))

# ==============================================================================
# Résolution globale et unifiée des cibles (Modèle unifié inspiré de 2005)
# ==============================================================================
ifeq ($(filter clean %.h,$(MAKECMDGOALS)),)
  # 1. Détermination du nom de base de la cible demandée
  TARGET_NAME = $(basename $(notdir $(MAKECMDGOALS)))
  TARGET_BASE = $(patsubst lib%,%,$(TARGET_NAME))

  # 2. Calcul du TARGET_HASH
  ifneq ($(filter %.so %.dll,$(MAKECMDGOALS)),)
    ifeq ($(OS),Windows_NT)
      TARGET_HASH = $(shell powershell -NoProfile -Command "$$s = '$(TARGET_BASE)'; $$bytes = [System.Text.Encoding]::UTF8.GetBytes($$s); $$hash = [System.Security.Cryptography.MD5]::Create().ComputeHash($$bytes); [BitConverter]::ToUInt32($$hash, 0)")
    else
      TARGET_HASH = $(shell printf '%s' "$(TARGET_BASE)" | md5sum | awk '{print strtonum("0x" substr($$1, 7, 2) substr($$1, 5, 2) substr($$1, 3, 2) substr($$1, 1, 2))}')
    endif
  else
    TARGET_HASH = 0
  endif
  override CFLAGS += -D__TARGET__=$(TARGET_HASH)

  # 3. Chemins d'inclusion
#  INC_PATH = -Iinclude -I$(dir $(lastword $(MAKEFILE_LIST)))include $(sort $(foreach dep, $(TARGET_DEPS), $(if $(and $(findstring include, $(dep)), $(findstring .h, $(dep))), -I$(dir $(dep)))))
  INC_PATH = -Iinclude -I$(dir $(lastword $(MAKEFILE_LIST)))include $(sort $(foreach dep, $(TARGET_DEPS), $(if $(findstring include/, $(dep)), -I$(dir $(dep)))))
#  LIB_PATH = -L$(BIN_PATH) $(sort $(patsubst %/bin/lib%,-L%/bin,$(filter %/bin/lib%, $(TARGET_DEPS))))
  LIB_PATH = -L$(BIN_PATH) $(sort $(foreach dep, $(TARGET_DEPS), $(if $(findstring /bin/, $(dep)), -L$(dir $(dep)))))
  vpath %.a $(BIN_PATH)
  vpath %$(MDLL) $(BIN_PATH)

  # 4. Liste des fichiers objet à partir des fichiers source
  ifeq ($(SRC),)
    OBJS = $(patsubst src/%.c, $(TMP_PATH)/%$(REGISTER_SIZE)$(MSYS).o, $(wildcard src/*.c))
  else
    OBJS = $(SRC:%.c=$(TMP_PATH)/%$(REGISTER_SIZE)$(MSYS).o)
  endif

  # 5.1. Extraction des headers externes nécessaires à la production
  INC_DEPS =  $(filter %.h, $(TARGET_DEPS))
  # 5.2. Extraction des archives statiques et les librairies dynamiques non standard depuis TARGET_DEPS
  LIB_DEPS = $(foreach lib, $(filter %.so %.dll %.a, $(TARGET_DEPS)), -l$(patsubst lib%,%,$(basename $(notdir $(lib))))$(REGISTER_SIZE)$(if $(filter %.a, $(lib)),$(MSYS),) )

  # 6. Mappage de la cible demandée vers son fichier réel dans bin/ ou debug/bin/
  ifneq ($(filter %.so %.dll,$(MAKECMDGOALS)),)
    $(MAKECMDGOALS): $(BIN_PATH)/lib$(TARGET_BASE)$(REGISTER_SIZE)$(MDLL)
  else ifneq ($(filter %.a,$(MAKECMDGOALS)),)
    $(MAKECMDGOALS): $(BIN_PATH)/lib$(TARGET_BASE)$(REGISTER_SIZE)$(MSYS).a
  else
    $(MAKECMDGOALS): $(BIN_PATH)/$(TARGET_NAME)$(REGISTER_SIZE)$(MEXE)
  endif
endif

# ==============================================================================
# Règles de construction finales (communes à toutes les cibles)
# ==============================================================================

# Exécutables
$(BIN_PATH)/%$(REGISTER_SIZE)$(MEXE): $(INC_DEPS) $(OBJS)
	@$(MKDIR) $(BIN_PATH)
	$(call execute,*****,Edition liens executable $@,Lié,$(LD) -m$(REGISTER_SIZE) $(OBJS) $(LIB_PATH) $(LIB_DEPS) $(LDFLAGS) -o $@)

# Archives statiques (.a)
$(BIN_PATH)/lib%$(REGISTER_SIZE)$(MSYS).a: $(INC_DEPS) $(OBJS)
	@$(MKDIR) $(BIN_PATH)
	$(call execute,*****,Création archive statique $@,Construite,$(AR) rcs $@ $(OBJS))

# Librairies dynamiques (.so, .dll)
$(BIN_PATH)/lib%$(REGISTER_SIZE)$(MDLL): $(INC_DEPS) $(OBJS)
	@$(MKDIR) $(BIN_PATH)
	$(call execute,*****,Edition liens dynamiques $@,Liée,$(LD) -m$(REGISTER_SIZE) $(OBJS) $(LIB_PATH) $(LIB_DEPS) $(LDFLAGS) -shared -o $@)
	$(PE_LIB_COPY)

# Fin Makefile