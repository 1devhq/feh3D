/* feh3D textured image and alpha-extruded logo software renderer.
 * GPL-2.0-only. A PNG is an RGBA texture, not a rasterized ASCII logo.
 * IMAGE = rectangular textured slab, EXTRUDE = alpha-shaped solid.
 */
#ifndef FEH3D_IMAGE_LOGO_H
#define FEH3D_IMAGE_LOGO_H
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <limits.h>
#include <zlib.h>

enum image_shape { IMAGE_SHAPE_SLAB = 1, IMAGE_SHAPE_EXTRUDE = 2 };
struct image_logo {
  int w, h;
  unsigned char *rgba;
};
static void image_logo_free(struct image_logo *im) {
  free(im->rgba); im->rgba=NULL; im->w=im->h=0;
}
static uint32_t image_be32(const unsigned char *p) {
  return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|
         ((uint32_t)p[2]<<8)|(uint32_t)p[3];
}
static int image_png_file(const char *path, struct image_logo *im) {
  static const unsigned char signature[8]={137,80,78,71,13,10,26,10};
  FILE *f=fopen(path,"rb");
  if(!f) { fprintf(stderr,"feh3D: cannot open logo image: %s\n",path);return 0; }
  unsigned char *file=NULL,*compressed=NULL,*raw=NULL;
  size_t len=0,clen=0;
  int ok=0,width=0,height=0,ctype=-1,channels=0,seen_ihdr=0,seen_iend=0;
  unsigned char palette[256][4];int palette_entries=0;
  for(int i=0;i<256;i++) {palette[i][0]=palette[i][1]=palette[i][2]=0;palette[i][3]=255;}
  if(fseek(f,0,SEEK_END)!=0)goto done;
  long flen=ftell(f);
  if(flen<33 || flen>16*1024*1024 || fseek(f,0,SEEK_SET)!=0)goto done;
  len=(size_t)flen;
  file=malloc(len);
  if(!file || fread(file,1,len,f)!=len || memcmp(file,signature,8))goto done;
  size_t off=8;
  while(off+12<=len) {
    uint32_t n=image_be32(file+off);
    if(n>len-off-12)goto done;
    const unsigned char *type=file+off+4,*data=file+off+8;
    if((uint32_t)crc32(crc32(0L,Z_NULL,0),type,(uInt)(n+4))!=image_be32(data+n))
      goto done;
    if(!memcmp(type,"IHDR",4)) {
      if(seen_ihdr||n!=13)goto done;
      width=(int)image_be32(data);height=(int)image_be32(data+4);
      ctype=data[9];
      if(width<1||height<1||width>1024||height>1024||data[8]!=8 ||
         data[10]!=0||data[11]!=0||data[12]!=0)goto done;
      if(ctype==0||ctype==3)channels=1;
      else if(ctype==4)channels=2;
      else if(ctype==2)channels=3;
      else if(ctype==6)channels=4;
      else goto done;
      seen_ihdr=1;
    } else if(!memcmp(type,"PLTE",4)) {
      if(n<3||n>768||n%3)goto done;
      palette_entries=(int)n/3;
      for(int j=0;j<palette_entries;j++)
        memcpy(palette[j],data+3*j,3);
    } else if(!memcmp(type,"tRNS",4)) {
      if(ctype==3) {
        if(n>256)goto done;
        for(uint32_t j=0;j<n;j++)palette[j][3]=data[j];
      }
    } else if(!memcmp(type,"IDAT",4)) {
      if(!seen_ihdr||clen+n>16*1024*1024)goto done;
      unsigned char *tmp=realloc(compressed,clen+n?clen+n:1);
      if(!tmp)goto done;
      compressed=tmp;
      memcpy(compressed+clen,data,n);clen+=n;
    } else if(!memcmp(type,"IEND",4)) {
      seen_iend=1;break;
    }
    off+=(size_t)n+12;
  }
  if(!seen_ihdr||!seen_iend||!clen||(ctype==3&&!palette_entries))goto done;
  size_t stride=(size_t)width*(size_t)channels;
  size_t rawlen=(stride+1)*(size_t)height;
  raw=malloc(rawlen);
  if(!raw)goto done;
  uLongf outlen=(uLongf)rawlen;
  if(uncompress(raw,&outlen,compressed,(uLong)clen)!=Z_OK||outlen!=rawlen)goto done;
  unsigned char *rgba=malloc((size_t)width*(size_t)height*4);
  unsigned char *scan=malloc(stride*(size_t)height);
  if(!rgba||!scan) {free(rgba);free(scan);goto done;}
  for(int y=0;y<height;y++) {
    const unsigned char *src=raw+(size_t)y*(stride+1)+1;
    unsigned char *dest=scan+(size_t)y*stride;
    const unsigned char *prev=y?scan+(size_t)(y-1)*stride:NULL;
    int filter=raw[(size_t)y*(stride+1)];
    if(filter>4) {free(rgba);free(scan);goto done;}
    for(size_t x=0;x<stride;x++) {
      unsigned char a=x>=(size_t)channels?dest[x-channels]:0;
      unsigned char b=prev?prev[x]:0;
      unsigned char c=prev&&x>=(size_t)channels?prev[x-channels]:0;
      int predictor=0;
      if(filter==1)predictor=a;
      if(filter==2)predictor=b;
      if(filter==3)predictor=(a+b)/2;
      if(filter==4) {
        int p=a+b-c,pa=abs(p-a),pb=abs(p-b),pc=abs(p-c);
        predictor=(pa<=pb&&pa<=pc)?a:(pb<=pc?b:c);
      }
      dest[x]=(unsigned char)(src[x]+predictor);
    }
    for(int x=0;x<width;x++) {
      const unsigned char *px=dest+(size_t)x*channels;
      unsigned char *dst=rgba+((size_t)y*width+x)*4;
      if(ctype==6) memcpy(dst,px,4);
      else if(ctype==2) {memcpy(dst,px,3);dst[3]=255;}
      else if(ctype==4) {dst[0]=dst[1]=dst[2]=px[0];dst[3]=px[1];}
      else if(ctype==0) {dst[0]=dst[1]=dst[2]=px[0];dst[3]=255;}
      else {if(px[0]>=palette_entries) {free(rgba);free(scan);goto done;}
            memcpy(dst,palette[px[0]],4);}
    }
  }
  free(scan);
  image_logo_free(im);
  im->w=width; im->h=height; im->rgba=rgba;
  ok=1;
done:
  fclose(f);free(file);free(compressed);free(raw);
  if(!ok)fprintf(stderr,"feh3D: unsupported or invalid PNG (requires 8-bit, non-interlaced PNG): %s\n",path);
  return ok;
}
struct image_vertex {float x,y,z,u,v;};
struct image_canvas {int w,h;float *depth;unsigned char *pixels;const struct image_logo *logo;};
static struct image_vertex image_project(float x,float y,float z,float u,float v,
    float a,float b,float c,int w,int h) {
  float ca=cosf(a),sa=sinf(a),cb=cosf(b),sb=sinf(b),cc=cosf(c),sc=sinf(c);
  float y1=y*ca-z*sa,z1=y*sa+z*ca;
  float x2=x*cb+z1*sb,z2=-x*sb+z1*cb;
  float x3=x2*cc-y1*sc,y3=x2*sc+y1*cc;
  float focal=(float)(w<h?w:h)*1.40f;
  float denom=4.4f+z2;
  if(denom<0.5f)denom=0.5f;
  struct image_vertex out={(float)w*0.5f+focal*x3/denom,
     (float)h*0.5f-focal*y3/denom,1.0f/denom,u,v};
  return out;
}
static void image_triangle(struct image_canvas *canvas,
    struct image_vertex a,struct image_vertex b,struct image_vertex c,
    int side, const unsigned char side_rgba[4]) {
  float area=(b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x);
  if(fabsf(area)<1e-5f)return;
  float xlo=fminf(a.x,fminf(b.x,c.x)),xhi=fmaxf(a.x,fmaxf(b.x,c.x));
  float ylo=fminf(a.y,fminf(b.y,c.y)),yhi=fmaxf(a.y,fmaxf(b.y,c.y));
  int minx=(int)floorf(xlo),maxx=(int)ceilf(xhi);
  int miny=(int)floorf(ylo),maxy=(int)ceilf(yhi);
  if(minx<0)minx=0;if(miny<0)miny=0;
  if(maxx>=canvas->w)maxx=canvas->w-1;
  if(maxy>=canvas->h)maxy=canvas->h-1;
  for(int y=miny;y<=maxy;y++)for(int x=minx;x<=maxx;x++) {
    float px=x+0.5f,py=y+0.5f;
    float w0=((b.x-px)*(c.y-py)-(b.y-py)*(c.x-px))/area;
    float w1=((c.x-px)*(a.y-py)-(c.y-py)*(a.x-px))/area;
    float w2=1.f-w0-w1;
    if(w0<-.0001f||w1<-.0001f||w2<-.0001f)continue;
    float depth=w0*a.z+w1*b.z+w2*c.z;
    size_t idx=(size_t)y*canvas->w+x;
    if(depth<canvas->depth[idx])continue;
    unsigned char rgba[4];
    if(side==1) memcpy(rgba,side_rgba,4);
    else {
      float inv=1.0f/depth;
      float u=(w0*a.u*a.z+w1*b.u*b.z+w2*c.u*c.z)*inv;
      float v=(w0*a.v*a.z+w1*b.v*b.z+w2*c.v*c.z)*inv;
      int tx=(int)(u*canvas->logo->w),ty=(int)(v*canvas->logo->h);
      if(tx<0)tx=0;if(tx>=canvas->logo->w)tx=canvas->logo->w-1;
      if(ty<0)ty=0;if(ty>=canvas->logo->h)ty=canvas->logo->h-1;
      memcpy(rgba,canvas->logo->rgba+((size_t)ty*canvas->logo->w+tx)*4,4);
      /* Textured edge walls pick the actual image edge at every pixel,
         rather than spreading one green/corner sample across a side. */
      if(side==2) {
        /* Hidden RGB in a transparent PNG pixel is not a visible color.
           Never turn that hidden data (often bright green) into an opaque
           strip. Use the visible edge color, or a neutral slab backing. */
        float alpha=(float)rgba[3]/255.f;
        for(int channel=0;channel<3;channel++)
          rgba[channel]=(unsigned char)(
            (rgba[channel]*alpha+side_rgba[channel]*(1.f-alpha))*0.55f);
        rgba[3]=255;
      }
    }
    if(rgba[3]<16)continue;
    canvas->depth[idx]=depth;
    unsigned char *dst=canvas->pixels+idx*4;
    memcpy(dst,rgba,4);
  }
}
static void image_quad(struct image_canvas *c,
  struct image_vertex a,struct image_vertex b,
  struct image_vertex d,struct image_vertex e,
  int side,const unsigned char col[4]) {
  image_triangle(c,a,b,d,side,col);
  image_triangle(c,a,d,e,side,col);
}
static void image_side(struct image_canvas *canvas,
    float x0,float y0,float x1,float y1,float thick,
    float a,float b,float c,const unsigned char base[4]) {
  /* Map both wall endpoints to the corresponding edge pixels.
     z moves through thickness while u,v follow the logo's actual edge. */
  float aspect=(float)canvas->logo->w/(float)canvas->logo->h;
  float hw=aspect>1.f?1.f:aspect,hh=aspect>1.f?1.f/aspect:1.f;
  float u0=(x0+hw)/(2.f*hw),u1=(x1+hw)/(2.f*hw);
  float v0=(hh-y0)/(2.f*hh),v1=(hh-y1)/(2.f*hh);
  struct image_vertex p=image_project(x0,y0, thick/2,u0,v0,a,b,c,canvas->w,canvas->h);
  struct image_vertex q=image_project(x1,y1, thick/2,u1,v1,a,b,c,canvas->w,canvas->h);
  struct image_vertex r=image_project(x1,y1,-thick/2,u1,v1,a,b,c,canvas->w,canvas->h);
  struct image_vertex s=image_project(x0,y0,-thick/2,u0,v0,a,b,c,canvas->w,canvas->h);
  image_quad(canvas,p,q,r,s,2,base);
}
static unsigned char *image_logo_frame(const struct image_logo *logo,
    int shape,float thickness,float a,float b,float c,int w,int h) {
  if(!logo->rgba||w<1||h<1||w>2048||h>2048)return NULL;
  struct image_canvas canvas={0};
  canvas.w=w;canvas.h=h;canvas.logo=logo;
  canvas.pixels=calloc((size_t)w*(size_t)h,4);
  canvas.depth=calloc((size_t)w*(size_t)h,sizeof(float));
  if(!canvas.pixels||!canvas.depth) {
    free(canvas.pixels);free(canvas.depth);return NULL;
  }
  float aspect=(float)logo->w/(float)logo->h;
  float hw=aspect>1.f?1.f:aspect,hh=aspect>1.f?1.f/aspect:1.f;
  struct image_vertex front[4],back[4];
  const float xs[4]={-hw,hw,hw,-hw},ys[4]={hh,hh,-hh,-hh};
  const float us[4]={0,1,1,0},vs[4]={0,0,1,1};
  for(int i=0;i<4;i++) {
    front[i]=image_project(xs[i],ys[i],thickness/2,us[i],vs[i],a,b,c,w,h);
    back[i]=image_project(xs[i],ys[i],-thickness/2,us[i],vs[i],a,b,c,w,h);
  }
  static const unsigned char black[4]={0,0,0,255};
  image_quad(&canvas,back[0],back[1],back[2],back[3],0,black);
  image_quad(&canvas,front[0],front[1],front[2],front[3],0,black);
  if(shape==IMAGE_SHAPE_SLAB) {
    for(int i=0;i<4;i++) {
      int j=(i+1)%4;
      int tx=(int)(us[i]*(logo->w-1)),ty=(int)(vs[i]*(logo->h-1));
      static const unsigned char backing[4]={70,70,75,255};
      image_side(&canvas,xs[i],ys[i],xs[j],ys[j],thickness,a,b,c,backing);
    }
  } else {
    /* Scan visible-alpha contour; side walls are present at every opaque ->
       transparent boundary instead of at the four image rectangle edges.
       Use at most 256 contour samples per dimension for bounded frame cost. */
    int step=(logo->w>256||logo->h>256)?
             ((logo->w>logo->h?logo->w:logo->h)+255)/256:1;
    for(int y=0;y<logo->h;y+=step)for(int x=0;x<logo->w;x+=step) {
      const unsigned char *color=logo->rgba+((size_t)y*logo->w+x)*4;
      if(color[3]<16)continue;
      float l=-hw+2*hw*x/logo->w,r=-hw+2*hw*(x+step)/logo->w;
      float t=hh-2*hh*y/logo->h,bo=hh-2*hh*(y+step)/logo->h;
      if(r>hw)r=hw;if(bo< -hh)bo=-hh;
      const int nx[4]={x,x+step,x,x},ny[4]={y-step,y,y+step,y};
      for(int edge=0;edge<4;edge++) {
        int sx=nx[edge],sy=ny[edge];
        int outside=sx<0||sy<0||sx>=logo->w||sy>=logo->h;
        if(!outside)outside=logo->rgba[((size_t)sy*logo->w+sx)*4+3]<16;
        if(!outside)continue;
        if(edge==0)image_side(&canvas,l,t,r,t,thickness,a,b,c,color);
        if(edge==1)image_side(&canvas,r,t,r,bo,thickness,a,b,c,color);
        if(edge==2)image_side(&canvas,r,bo,l,bo,thickness,a,b,c,color);
        if(edge==3)image_side(&canvas,l,bo,l,t,thickness,a,b,c,color);
      }
    }
  }
  free(canvas.depth);
  return canvas.pixels;
}
#endif
