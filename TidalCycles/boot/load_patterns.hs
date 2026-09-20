:{
load_patterns :: String -> IO String
load_patterns _ = do
    let dir = "/home/embryonia/Desktop/Embryologic_Engine/TidalCycles/pattern_modules"
    fs <- listDirectory dir
    let files = sort
          [ dir </> f
          | f <- fs
          , takeExtension f == ".tidal"
          ]
    return $ unlines [":script " ++ f | f <- files]
:}