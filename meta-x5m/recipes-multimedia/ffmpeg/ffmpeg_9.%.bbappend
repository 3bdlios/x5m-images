# Audio plugins take raw sound from ffmpeg (-f s16le / wav); the common settings switch these outputs off.
EXTRA_FFCONF:append:class-target = " \
    --enable-muxer=pcm_s16le \
    --enable-muxer=pcm_s24le \
    --enable-muxer=pcm_s32le \
    --enable-muxer=pcm_f32le \
    --enable-muxer=wav \
    --enable-muxer=null \
    --enable-muxer=flac \
    --enable-muxer=ogg \
    --enable-muxer=hls \
    --enable-encoder=pcm_s24le \
    --enable-encoder=pcm_s32le \
    --enable-encoder=pcm_f32le \
    --enable-encoder=flac \
    --enable-protocol=hls \
"
