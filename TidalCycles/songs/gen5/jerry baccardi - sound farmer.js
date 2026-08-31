// 1. 0:00 | intro
    // transition: riser
// 2. 0:21 | instrumental
    // transition: pause
// 3. 0:42 | vocals
    // transition: lull + riser
// 4. 1:35 | peak
    // transition: break

setCpm(170/4)

$intro: n("<[0!128] ->/2".transpose("<0 -2>/4"))
    .scale("E4:minor")
    .sound("z_square")
    .lpf(saw.range(0, 5000).slow(2))
    .mask("<t!8 -!8>")
    // .hush()

$riser: s("white!64")
    .lpf(saw.range(0,1000).fast(2))
    .mask("<-!3 [- t]>")
    .slow(2)

let drums = stack(
    s("<bd sd>"),
    s("<[hh!4]>").lpf(2000)
)
    .fast(2)

let rhythm = n("0,4")
    .euclid(3,8)
    .scale("E2:minor")
    .scaleTranspose("<0 -2>/4")
    .sound("gm_electric_guitar_muted")

$instrumental: stack(
    drums,
    rhythm
)
    .mask("<-!8 t!8>")