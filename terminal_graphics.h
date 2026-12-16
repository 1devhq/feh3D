/* feh3D: portable CPU raster -> PNG -> terminal image protocols.
   GPL-2.0-only. No GPU acceleration is implied by terminal image support. */
#ifndef FEH3D_TERMINAL_GRAPHICS_H
#define FEH3D_TERMINAL_GRAPHICS_H

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <zlib.h>

enum graphics_mode {
  GRAPHICS_AUTO = 0, GRAPHICS_ASCII, GRAPHICS_KITTY, GRAPHICS_ITERM2
};

static int graphics_resolve(int requested) {
  if (requested != GRAPHICS_AUTO) return requested;
  if (!isatty(STDOUT_FILENO)) return GRAPHICS_ASCII;
  const char *program = getenv("TERM_PROGRAM");
  const char *term = getenv("TERM");
  if ((program && (!strcmp(program, "iTerm.app") ||
                   !strcmp(program, "iTerm2"))))
    return GRAPHICS_ITERM2;
  if (getenv("KITTY_WINDOW_ID") || getenv("GHOSTTY_RESOURCES_DIR") ||
      (program && (!strcmp(program,"WezTerm") || !strcmp(program,"ghostty"))) ||
      (term && (strstr(term, "kitty") || strstr(term, "ghostty"))))
    return GRAPHICS_KITTY;
  return GRAPHICS_ASCII;
}

static void graphics_write_be32(unsigned char *p, uint32_t n) {
  p[0]=(unsigned char)(n>>24); p[1]=(unsigned char)(n>>16);
  p[2]=(unsigned char)(n>>8); p[3]=(unsigned char)n;
}
static int graphics_append_chunk(unsigned char *out, size_t cap,
                                  size_t *at, const char name[4],
                                  const unsigned char *data, size_t n) {
  if (n > UINT32_MAX || *at > cap || cap-*at < n+12) return 0;
  graphics_write_be32(out+*at, (uint32_t)n);
  memcpy(out+*at+4, name, 4);
  if(n) memcpy(out+*at+8, data, n);
  uLong crc=crc32(0L,Z_NULL,0);
  crc=crc32(crc,out+*at+4,(uInt)(n+4));
  graphics_write_be32(out+*at+8+n,(uint32_t)crc);
  *at+=n+12;
  return 1;
}
/* Encodes RGBA pixels as a standard PNG using the system zlib.
   Result is malloc-owned. All sizes are checked before allocation. */
static unsigned char *graphics_png_rgba(const unsigned char *pixels,
          int width,int height,size_t *result_size) {
  *result_size=0;
  if(!pixels || width<1 || height<1 || width>2048 || height>2048) return NULL;
  size_t row=(size_t)width*4, rawlen=(row+1)*(size_t)height;
  unsigned char *raw=malloc(rawlen);
  if(!raw) return NULL;
  for(int y=0;y<height;y++) {
    raw[(size_t)y*(row+1)]=0;
    memcpy(raw+(size_t)y*(row+1)+1,pixels+(size_t)y*row,row);
  }
  uLongf bound=compressBound((uLong)rawlen);
  unsigned char *compressed=malloc((size_t)bound);
  if(!compressed) { free(raw); return NULL; }
  int ret=compress2(compressed,&bound,raw,(uLong)rawlen,Z_BEST_SPEED);
  free(raw);
  if(ret!=Z_OK) { free(compressed); return NULL; }
  size_t cap=(size_t)bound+8+25+12+12;
  unsigned char *png=malloc(cap);
  if(!png) { free(compressed); return NULL; }
  static const unsigned char sig[8]={137,80,78,71,13,10,26,10};
  memcpy(png,sig,8);
  size_t at=8;
  unsigned char ihdr[13]={0};
  graphics_write_be32(ihdr,(uint32_t)width);
  graphics_write_be32(ihdr+4,(uint32_t)height);
  ihdr[8]=8;ihdr[9]=6; /* RGBA */
  int ok=graphics_append_chunk(png,cap,&at,"IHDR",ihdr,sizeof(ihdr))
       && graphics_append_chunk(png,cap,&at,"IDAT",compressed,(size_t)bound)
       && graphics_append_chunk(png,cap,&at,"IEND",NULL,0);
  free(compressed);
  if(!ok) { free(png);return NULL; }
  *result_size=at;
  return png;
}

static char *graphics_base64(const unsigned char *in,size_t len,size_t *outlen) {
  static const char table[]="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  if(len>(SIZE_MAX-3)/4*3)return NULL;
  size_t n=((len+2)/3)*4;
  char *out=malloc(n+1);
  if(!out)return NULL;
  size_t j=0;
  for(size_t i=0;i<len;i+=3) {
    unsigned a=in[i],b=i+1<len?in[i+1]:0,c=i+2<len?in[i+2]:0;
    out[j++]=table[a>>2];
    out[j++]=table[((a&3)<<4)|(b>>4)];
    out[j++]=i+1<len?table[((b&15)<<2)|(c>>6)]:'=';
    out[j++]=i+2<len?table[c&63]:'=';
  }
  out[j]='\0';*outlen=j;return out;
}

/* Emit one PNG frame at an absolute terminal-cell position. The logo image
   occupies only the animation area; system info remains ordinary text.
   Kitty reuses a stable image ID and placement to avoid unbounded images. */
static int graphics_emit_png(int mode,const unsigned char *png,size_t pnglen,
           int columns,int rows,int top,int left) {
  size_t encoded_len=0;
  char *b64=graphics_base64(png,pnglen,&encoded_len);
  if(!b64)return 0;
  printf("\033[%d;%dH",top+1,left+1);
  if(mode==GRAPHICS_ITERM2) {
    printf("\033]1337;File=inline=1;size=%zu;width=%d;height=%d;"
           "preserveAspectRatio=1;doNotMoveCursor=1:",
           pnglen,columns,rows);
    fwrite(b64,1,encoded_len,stdout);
    putchar('\a');
  } else if(mode==GRAPHICS_KITTY) {
    static unsigned int image_id=0;
    if(!image_id)image_id=100000u+(unsigned int)getpid()%10000000u;
    size_t i=0;
    int first=1;
    while(i<encoded_len) {
      size_t n=encoded_len-i;
      if(n>4096)n=4096;
      int more=i+n<encoded_len;
      if(first)
        printf("\033_Ga=T,f=100,t=d,i=%u,p=1,q=2,C=1,"
               "c=%d,r=%d,m=%d;",image_id,columns,rows,more);
      else
        printf("\033_Gm=%d;",more);
      fwrite(b64+i,1,n,stdout);
      fwrite("\033\\",1,2,stdout);
      first=0;
      i+=n;
    }
  }
  free(b64);
  fflush(stdout);
  return 1;
}
#endif
