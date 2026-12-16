/* feh3D optional local-media decoders.
 * GPL-2.0-only. Native PNG decoding is in image_logo.h.
 * Other images: ImageMagick/FFmpeg via argv (never through a shell).
 * Video: FFmpeg raw RGBA frames, no audio, limited size/fps.
 */
#ifndef FEH3D_MEDIA_INPUT_H
#define FEH3D_MEDIA_INPUT_H
#include <sys/types.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <fcntl.h>
#include <unistd.h>
#include <signal.h>
#include <errno.h>

#define MEDIA_VIDEO_WIDTH 128
#define MEDIA_VIDEO_HEIGHT 128
#define MEDIA_FRAME_BYTES (MEDIA_VIDEO_WIDTH*MEDIA_VIDEO_HEIGHT*4)

struct media_video {
  pid_t child;
  int pipe_fd;
  int fps;
  char path[1024];
  unsigned char rgba[MEDIA_FRAME_BYTES];
};
static int media_is_local_file(const char *path) {
  struct stat st;
  return path && *path && stat(path,&st)==0 && S_ISREG(st.st_mode);
}
/* Execute only an explicit trusted decoder binary and fixed argv.
 * The user file path is always one argv item, never shell source. */
static int media_exec_to_fd(char *const args[],int fd) {
  pid_t child=fork();
  if(child<0)return 0;
  if(child==0) {
    int nullfd=open("/dev/null",O_RDONLY);
    if(nullfd>=0) {dup2(nullfd,STDIN_FILENO);close(nullfd);}
    if(dup2(fd,STDOUT_FILENO)<0)_exit(127);
    close(fd);
    execvp(args[0],args);
    _exit(127);
  }
  int status=0;
  while(waitpid(child,&status,0)<0) {
    if(errno!=EINTR)return 0;
  }
  return WIFEXITED(status) && WEXITSTATUS(status)==0;
}
static int media_convert_image(const char *path,struct image_logo *logo) {
  if(!media_is_local_file(path)) {
    fprintf(stderr,"feh3D: image must be a readable local file: %s\n",path);
    return 0;
  }
  char temporary[]="/tmp/feh3d-image-XXXXXX";
  int fd=mkstemp(temporary);
  if(fd<0)return 0;
  int ok=0;
  /* ImageMagick supports JPEG/JPG, WebP, SVG and JXL when its
   * corresponding codec/delegate is installed. */
  char *const magick[]={"magick",(char *)path,"-auto-orient",
       "-resize","1024x1024>","PNG32:-",NULL};
  char *const convert[]={"convert",(char *)path,"-auto-orient",
       "-resize","1024x1024>","PNG32:-",NULL};
  char *const ffmpeg[]={"ffmpeg","-hide_banner","-loglevel","error",
       "-nostdin","-i",(char *)path,"-frames:v","1",
       "-vf","scale=1024:1024:force_original_aspect_ratio=decrease",
       "-pix_fmt","rgba","-f","image2pipe","-vcodec","png","-",NULL};
  char *const *decoders[]={magick,convert,ffmpeg,NULL};
  for(int i=0;decoders[i];i++) {
    if(ftruncate(fd,0)!=0||lseek(fd,0,SEEK_SET)<0)break;
    if(media_exec_to_fd(decoders[i],fd) &&
       image_png_file(temporary,logo)) {ok=1;break;}
  }
  close(fd);
  unlink(temporary);
  if(!ok)
    fprintf(stderr,"feh3D: no installed decoder could read '%s'. "
      "Install ImageMagick or FFmpeg with the relevant codec (JXL is optional).\n",
      path);
  return ok;
}
static int media_load_image(const char *path,struct image_logo *logo) {
  if(!media_is_local_file(path)) {
    fprintf(stderr,"feh3D: missing or non-local image: %s\n",path);
    return 0;
  }
  unsigned char sig[8]={0};
  static const unsigned char pngsig[8]={137,80,78,71,13,10,26,10};
  FILE *f=fopen(path,"rb");
  if(!f)return 0;
  size_t n=fread(sig,1,8,f);
  fclose(f);
  if(n==8&&!memcmp(sig,pngsig,8) && image_png_file(path,logo))return 1;
  return media_convert_image(path,logo);
}
static void media_video_stop(struct media_video *v) {
  if(v->pipe_fd>=0) {close(v->pipe_fd);v->pipe_fd=-1;}
  if(v->child>0) {
    kill(v->child,SIGTERM);
    int status;
    while(waitpid(v->child,&status,0)<0&&errno==EINTR){}
    v->child=0;
  }
}
static int media_video_start(struct media_video *v,const char *path,int fps) {
  if(!media_is_local_file(path) || strlen(path)>=sizeof(v->path) ||
     fps<1||fps>15)return 0;
  memset(v,0,sizeof(*v));
  v->pipe_fd=-1;
  v->fps=fps;
  snprintf(v->path,sizeof(v->path),"%s",path);
  int fds[2];
  if(pipe(fds)!=0)return 0;
  pid_t child=fork();
  if(child<0){close(fds[0]);close(fds[1]);return 0;}
  if(child==0) {
    close(fds[0]);
    if(dup2(fds[1],STDOUT_FILENO)<0)_exit(127);
    close(fds[1]);
    int devnull=open("/dev/null",O_RDONLY);
    if(devnull>=0){dup2(devnull,STDIN_FILENO);close(devnull);}
    char filter[240];
    snprintf(filter,sizeof(filter),
      "fps=%d,scale=%d:%d:force_original_aspect_ratio=decrease,"
      "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black",
      fps,MEDIA_VIDEO_WIDTH,MEDIA_VIDEO_HEIGHT,
      MEDIA_VIDEO_WIDTH,MEDIA_VIDEO_HEIGHT);
    char *const args[]={"ffmpeg","-hide_banner","-loglevel","error",
      "-nostdin","-re","-stream_loop","-1","-i",v->path,
      "-an","-sn","-vf",filter,
      "-pix_fmt","rgba","-f","rawvideo","pipe:1",NULL};
    execvp(args[0],args);
    _exit(127);
  }
  close(fds[1]);
  v->child=child;
  v->pipe_fd=fds[0];
  return 1;
}
/* Fetch exactly one bounded frame. FFmpeg's -re throttles playback to
 * real time; rotation is advanced independently by the normal frame loop. */
static int media_video_next(struct media_video *v,struct image_logo *im) {
  if(v->pipe_fd<0)return 0;
  size_t got=0;
  while(got<MEDIA_FRAME_BYTES) {
    ssize_t n=read(v->pipe_fd,v->rgba+got,MEDIA_FRAME_BYTES-got);
    if(n<0 && errno==EINTR)continue;
    if(n<=0)return 0;
    got+=(size_t)n;
  }
  if(!im->rgba || im->w!=MEDIA_VIDEO_WIDTH ||
     im->h!=MEDIA_VIDEO_HEIGHT) {
    unsigned char *pixels=malloc(MEDIA_FRAME_BYTES);
    if(!pixels)return 0;
    image_logo_free(im);
    im->rgba=pixels;im->w=MEDIA_VIDEO_WIDTH;im->h=MEDIA_VIDEO_HEIGHT;
  }
  memcpy(im->rgba,v->rgba,MEDIA_FRAME_BYTES);
  return 1;
}
#endif
