import Data.List (intercalate, sort)
:set -package process
import System.Process (readProcess)
:set -package filepath
import System.FilePath ((</>), takeExtension)
:set -package directory
import System.Directory (listDirectory, doesDirectoryExist)

import Control.Monad (filterM, forM)

-- src: ~/.cabal/store/ghc-8.8.4/tidal-1.10.2-301b9cbfcbd3cf0c5d5389e4ba427195584fd87f63d9ac8056aaf7b21576a4d0/share/BootTidal.hs

:set -fno-warn-orphans -Wno-type-defaults -XMultiParamTypeClasses -XOverloadedStrings
:set prompt ""

-- Import all the boot functions and aliases.
import Sound.Tidal.Boot

default (Rational, Integer, Double, Pattern String)

-- Create a Tidal Stream with the default settings.
-- To customize these settings, use 'mkTidalWith' instead
-- tidalInst <- mkTidal

-- tidalInst <- mkTidalWith [(superdirtTarget { oLatency = 0.01 }, [superdirtShape])] (defaultConfig {cFrameTimespan = 1/50, cProcessAhead = 1/20})

:script /home/embryonia/Desktop/Embryologic_Engine/TidalCycles/boot/osc_targets.tidal

:script /home/embryonia/Desktop/Embryologic_Engine/TidalCycles/boot/load_patterns.hs


-- This orphan instance makes the boot aliases work!
-- It has to go after you define 'tidalInst'.
instance Tidally where tidal = tidalInst

-- `enableLink` and `disableLink` can be used to toggle synchronisation using the Link protocol.
-- Uncomment the next line to enable Link on startup.
-- enableLink

-- You can also add your own aliases in this file. For example:
-- fastsquizzed pat = fast 2 $ pat # squiz 1.5

:set prompt "tidal> "
:set prompt-cont ""

-- :script /home/embryonia/Desktop/Embryologic_Engine/TidalCycles/osc/plugin.tidal

-- TIME
-- :script /home/embryonia/Desktop/Embryologic_Engine/TidalCycles/osc/time_channel.tidal
