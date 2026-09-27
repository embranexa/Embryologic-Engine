:{
do
    let baseDir = "/home/embryonia/Desktop/Embryologic_Engine/TidalCycles/pattern_modules"
        outputFile = "/home/embryonia/Desktop/Embryologic_Engine/TidalCycles/run/patterns.ghci"

    contents <- listDirectory baseDir

    subDirs <- filterM
        (\d -> doesDirectoryExist (baseDir </> d))
        contents

    nestedFiles <- forM subDirs $ \sub -> do
        let targetDir = baseDir </> sub
        fs <- listDirectory targetDir
        return
            [ targetDir </> f
            | f <- fs
            , takeExtension f == ".tidal"
            ]

    let allFiles = sort (concat nestedFiles)

    writeFile outputFile $
        unlines
            [ ":script \"" ++ f ++ "\""
            | f <- allFiles
            ]
:}