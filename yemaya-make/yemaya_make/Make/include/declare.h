/******************************************************************************\
* Fichier:                                Création                             *
*   declare.h                               30/06/2009                         *
* ---------------------------------------------------------------------------- *
* Auteur:                                                                      *
*   Romain Légault                        Copyright (c) 2009                   *
* ---------------------------------------------------------------------------- *
* Objet:                                                                       *
*  Macro de déclaration de visibilité des fonctions. Les librairies dynamiques +
+  soivent exporter leurs API mais garder invisibles les fonctions internes.   *
* ---------------------------------------------------------------------------- *
* Evolution:                                                                   *
*  18/01/23: On différencie la compilation en cours qui doit éventuellement    +
+            exporter des API des librairies externes dont on doit importer    +
+            les API.                                                          *
\******************************************************************************/

#ifndef __PRIVATE__ // la visibilité d'une fonction interne reste constante durant la compilatio
  #if defined _WIN32 || defined __CYGWIN__
    #define __PRIVATE__
  #else
    #if __GNUC__ >= 4
      #define __PRIVATE__   __attribute__ ((visibility ("hidden")))
    #else
      #define __PRIVATE__
    #endif
  #endif
#endif

#undef __PUBLIC__ // On met à jour la visibilté pour le fichuer parent qui inclut celui-ci
#if defined _WIN32 || defined __CYGWIN__ // Environnement Windows
  #if defined __TARGET__ && __OWNER__ == __TARGET__ // SI la cible est connue et le fichier d'entête parent appartient à la cible => export des fonctions publiques
    #ifdef __GNUC__
      #define __PUBLIC__    __attribute__ ((dllexport))
    #else
      #define __PUBLIC__    __declspec(dllexport)
    #endif
  #else
    #ifdef __GNUC__
      #define __PUBLIC__    __attribute__ ((dllimport))
    #else
      #define __PUBLIC__    __declspec(dllimport)
    #endif
  #endif
#else // Sous Linux
  #if __GNUC__ >= 4
    #if defined __TARGET__ && __OWNER__ == __TARGET__
      #define __PUBLIC__    __attribute__ ((visibility ("default")))
    #else
      #define __PUBLIC__
    #endif
  #else
    #define __PUBLIC__
  #endif
#endif

/* declare.h */
