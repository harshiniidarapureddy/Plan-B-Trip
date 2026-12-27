from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from .auth_forms import SignupForm
from django.views.decorators.cache import never_cache
from django.db import IntegrityError, transaction
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from .models import Place, SavedPlace, StoryPhoto


from django.db.models import Avg, Count, Q, F, Value, Case, When, CharField
from django.db.models.functions import StrIndex, Substr


import json
from pathlib import Path

CATALOG_MEDIA = json.loads(Path(__file__).with_name("catalog_media.json").read_text(encoding="utf-8"))


def home(request):
    from .models import TravelStory
    votes = {}
    reviews = TravelStory.objects.filter(
        visibility='public', is_approved=True, user__traveler_profile__visibility='public',
        rating__gte=4,
    ).values('place_id', 'best_for').annotate(total=Count('user_id', distinct=True))
    for review in reviews:
        votes.setdefault(review['place_id'], {})[review['best_for']] = review['total']


    places = Place.objects.annotate(
        has_photo=~Q(image_url=''),
        has_verified_silent_video=Q(travel_tips__contains='Plan B verified silent video'),
        media_credit=Case(
            When(travel_tips__contains='Photo/video credit:', then=Substr('travel_tips', StrIndex('travel_tips', Value('Photo/video credit:')))),
            default=Value(''), output_field=CharField()
        ),

        average_rating=Avg(
            'stories__rating',
            filter=Q(stories__is_approved=True)
        ),

        review_count=Count(
            'stories',
            filter=Q(stories__is_approved=True)
        ),

        total_minutes=(
            F('visit_minutes') +
            F('round_trip_minutes')
        )

    ).order_by(
        '-has_photo',
        '-is_recommended',
        '-average_rating',
        '-review_count',
        '-id'
    )

    saved_ids = set()

    if request.user.is_authenticated:
        saved_ids = set(
            SavedPlace.objects.filter(
                user=request.user
            ).values_list('place_id', flat=True)
        )

    hero_places = places.filter(
        image_url__gt=''
    )[:6]

    recommended_places = places.filter(
        Q(is_recommended=True) |
        Q(average_rating__gte=4)
    )[:6]

    hidden_gems = places.filter(
        is_hidden_gem=True
    )[:6]

    budget_places = places.filter(
        budget__lte=500
    )[:6]

    return render(request, 'home.html', {
        'places': places,
        'catalog_media': CATALOG_MEDIA,
        'place_data': [
            {
                'id': place.pk, 'name': place.name, 'city': place.city,
                'state': place.state, 'category': place.category,
                'description': place.description, 'tips': place.travel_tips,
                'budget': place.budget, 'lat': place.latitude, 'lon': place.longitude,
                'mapUrl': place.map_url, 'photoSearch': '', 'videoSearch': '',
                'hidden': place.is_hidden_gem, 'recommended': place.is_recommended,
                'featureCode': '', 'votes': votes.get(place.pk, {}),
            }
            for place in places
        ],
        'saved_ids': sorted(saved_ids),
        'hero_places': hero_places,
        'recommended_places': recommended_places,
        'hidden_gems': hidden_gems,
        'budget_places': budget_places,
    })


@never_cache
def signup(request):
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        form = SignupForm(request.POST)

        if form.is_valid():
            try:
                with transaction.atomic():
                    user = form.save()
                    login(request, user)
            except IntegrityError:
                if not form._meta.model.objects.filter(username=form.cleaned_data['username']).exists():
                    raise
                form.add_error('username', form.duplicate_error())
            else:
                return redirect('home')
    else:
        form = SignupForm()

    return render(request, 'signup.html', {
        'form': form
    })


@login_required(login_url='login')
@require_POST
def toggle_save(request, place_id):
    place = get_object_or_404(Place, id=place_id)

    saved, created = SavedPlace.objects.get_or_create(
        user=request.user,
        place=place
    )

    if not created:
        saved.delete()

    return redirect('wishlist' if request.POST.get('source') == 'wishlist' else 'home')


@login_required(login_url='login')
def wishlist(request):
    saved_places = SavedPlace.objects.filter(
        user=request.user
    ).select_related('place').order_by('-saved_at')

    return render(request, 'wishlist.html', {
        'saved_places': saved_places
    })

from .forms import TravelStoryForm
from .models import TravelStory


@login_required(login_url='login')
def share_story(request, place_id):
    from io import BytesIO
    from uuid import uuid4
    from PIL import Image, ImageOps
    from django.core.files.base import ContentFile
    from django.db import transaction

    place = get_object_or_404(Place, id=place_id)

    existing_story = TravelStory.objects.filter(
        user=request.user,
        place=place
    ).first()

    if request.method == 'POST':

        form = TravelStoryForm(
            request.POST,
            request.FILES,
            instance=existing_story
        )

        if form.is_valid():

            photos = form.cleaned_data.get('photos', [])
            make_public = form.cleaned_data.get(
                'make_public', False
            )

            # Every newly submitted or edited place experience is checked on
            # this machine before it is persisted or made visible to others.
            moderation_unavailable = False
            try:
                from .moderation import moderate_text, moderate_upload, ModerationUnavailable
                story_text = ' '.join(str(form.cleaned_data.get(field) or '') for field in ('title', 'experience', 'hidden_spot', 'travel_tip'))
                moderate_text(story_text)
                for photo in photos:
                    moderate_upload(photo)
                if existing_story:
                    # Recheck all old and new media before a re-edited story
                    # can be submitted for public approval.
                    for saved_photo in existing_story.photos.all():
                        with saved_photo.image.open('rb') as stored_image:
                            stored_image.name = saved_photo.image.name
                            moderate_upload(stored_image)
            except ModerationUnavailable:
                # Save as owner-only when safety inference is offline; never
                # honour an attempted public visibility without a model pass.
                moderation_unavailable = True
                make_public = False
            except Exception as exc:
                from .moderation import ModerationRejected
                if isinstance(exc, ModerationRejected):
                    form.add_error(None, str(exc))
                else:
                    form.add_error(None, 'The local AI check failed. Nothing was shared; please try again later.')
                return render(request, 'share_story.html', {'form': form, 'place': place})

            processed_photos = []

            try:
                for photo in photos:
                    photo.seek(0)

                    with Image.open(photo) as image:

                        if image.width * image.height > 20000000:
                            raise ValueError

                        image = ImageOps.exif_transpose(image)
                        image.thumbnail((1600, 1600))
                        image = image.convert('RGB')

                        output = BytesIO()

                        image.save(
                            output,
                            format='JPEG',
                            quality=85,
                            optimize=True
                        )

                        processed_photos.append(
                            ContentFile(
                                output.getvalue(),
                                name=f"{uuid4().hex}.jpg"
                            )
                        )

            except (OSError, ValueError, Image.DecompressionBombError):

                form.add_error(
                    'photos',
                    'Invalid image or image exceeds 20 megapixels.'
                )

            else:
                with transaction.atomic():

                    story = form.save(commit=False)
                    story.user = request.user
                    story.place = place
                    story.is_approved = False
                    story.visibility = 'public' if make_public else 'private'
                    story.save()

                    for photo in processed_photos:

                        StoryPhoto.objects.create(
                            story=story,
                            image=photo,
                            is_public=make_public and not moderation_unavailable,
                            is_approved=False
                        )

                if moderation_unavailable:
                    from django.contrib import messages
                    messages.warning(request, 'Saved as a private draft for you only. It was not shared because the local AI check is unavailable.')

                return redirect(
                    'place_stories',
                    place_id=place.id
                )

    else:
        form = TravelStoryForm(instance=existing_story)

    return render(request, 'share_story.html', {
        'form': form,
        'place': place
    })

def place_stories(request, place_id):

    place = get_object_or_404(Place, id=place_id)

    from .models import TravelStory
    stories = TravelStory.objects.filter(place=place)
    if request.user.is_authenticated:
        stories = stories.filter(Q(is_approved=True, visibility='public', user__traveler_profile__visibility='public') | Q(user=request.user))
    else:
        stories = stories.filter(is_approved=True, visibility='public', user__traveler_profile__visibility='public')
    stories = stories.select_related('user').prefetch_related('photos')

    return render(request, 'place_stories.html', {
        'place': place,
        'stories': stories
    })
from django.http import FileResponse, Http404
from .models import StoryPhoto



@login_required(login_url='login')
@require_POST
def delete_story(request, story_id):
    """Delete only the signed-in owner's story and its uploaded photo files."""
    from django.db import transaction
    from .models import TravelStory

    story = get_object_or_404(
        TravelStory.objects.select_related('place'),
        id=story_id,
        user=request.user,
    )
    place_id = story.place_id
    files = [(photo.image.storage, photo.image.name)
             for photo in story.photos.all() if photo.image]
    with transaction.atomic():
        story.delete()
        for storage, name in files:
            transaction.on_commit(
                lambda storage=storage, name=name: storage.delete(name)
            )
    return redirect('place_stories', place_id=place_id)


def view_photo(request, photo_id):
    photo = get_object_or_404(
        StoryPhoto.objects.select_related('story'),
        id=photo_id
    )

    is_owner = (
        request.user.is_authenticated and
        request.user == photo.story.user
    )

    is_admin = request.user.is_staff

    is_public = (
        photo.is_public and
        photo.is_approved and
        photo.story.is_approved and
        photo.story.visibility == 'public' and
        getattr(photo.story.user, 'traveler_profile', None) is not None and
        photo.story.user.traveler_profile.visibility == 'public'
    )

    if not (is_owner or is_admin or is_public):
        raise Http404

    try:
        response = FileResponse(
            photo.image.open('rb')
        )
    except FileNotFoundError:
        raise Http404

    response['Cache-Control'] = 'private, no-store'
    return response

from datetime import timedelta
from io import BytesIO
from uuid import uuid4
from PIL import Image, ImageOps, UnidentifiedImageError
from django import forms
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import CloseFriend, FollowRequest, Place, TravelerProfile, TravelComment, TravelMoment, TravelPost, TravelReel

class ProfileForm(forms.ModelForm):
    class Meta:
        model = TravelerProfile
        fields = ['avatar', 'visibility']
    def clean_avatar(self):
        f=self.cleaned_data.get('avatar')
        if f and f.size>5*1024*1024: raise forms.ValidationError('Profile photos must be 5 MB or smaller.')
        if f:
            try:
                with Image.open(f) as im:
                    if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>20000000: raise ValueError
                    im.verify()
                f.seek(0)
            except Exception:
                raise forms.ValidationError('Use a valid JPG, PNG or WebP profile photo under 20 megapixels.')
        return f

class PostForm(forms.ModelForm):
    moderation_notice = ''
    class Meta:
        model = TravelPost
        fields = ['place', 'caption', 'photo', 'video', 'visibility']
    def clean(self):
        data = super().clean()
        if bool(data.get('photo')) == bool(data.get('video')):
            raise forms.ValidationError('Add either one photo or one silent video.')
        upload = data.get('photo') or data.get('video')
        if upload and upload.size > 25 * 1024 * 1024:
            raise forms.ValidationError('Uploads must be 25 MB or smaller.')
        if data.get('video') and not (data['video'].name.lower().endswith(('.mp4', '.webm'))):
            raise forms.ValidationError('Videos must be MP4 or WebM. Audio tracks are not inspected here; upload silent clips only.')
        if data.get('photo'):
            f = data['photo']
            try:
                with Image.open(f) as im:
                    if im.format not in ('JPEG', 'PNG', 'WEBP') or im.width * im.height > 20000000: raise ValueError
                    im.verify()
                f.seek(0)
            except Exception:
                raise forms.ValidationError('Use a valid JPG, PNG or WebP photo under 20 megapixels.')
        self.moderation_notice = ''
        if upload:
            from .moderation import moderate_submission, ModerationRejected, ModerationUnavailable
            try:
                moderate_submission(data.get('caption', ''), [upload])
            except ModerationRejected as exc:
                raise forms.ValidationError(str(exc))
            except ModerationUnavailable as exc:
                # Keep the owner's new content as a private draft while the
                # local model/toolchain is unavailable. Never distribute it.
                data['visibility'] = 'private'
                self.moderation_notice = str(exc)
        return data

class MomentForm(PostForm):
    class Meta(PostForm.Meta):
        model = TravelMoment
        fields = ['place', 'caption', 'photo', 'video', 'visibility']

class CommentForm(forms.ModelForm):
    class Meta:
        model = TravelComment
        fields = ['body']

def _profile(user):
    return TravelerProfile.objects.get_or_create(user=user)[0]

def _can_view(author, visibility, approved, viewer):
    if viewer.is_authenticated and (viewer.pk == author.pk or viewer.is_staff): return True
    if visibility == 'public' and approved and _profile(author).visibility == 'public': return True
    if not viewer.is_authenticated: return False
    if visibility == 'followers':
        return FollowRequest.objects.filter(follower=viewer, followed=author, status='accepted').exists()
    if visibility == 'close_friends':
        return CloseFriend.objects.filter(owner=author, friend=viewer).exists()
    return False

@login_required(login_url='login')
def social_home(request):
    _profile(request.user)
    form = PostForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False); post.author=request.user; post.is_approved=False; post.save()
        if post.video: TravelReel.objects.create(post=post)
        if form.moderation_notice:
            from django.contrib import messages
            messages.warning(request, 'Saved as a private draft for you only. It was not shared because the local AI check is unavailable.')
        return redirect('social_home')
    posts, moments = _visible_social_rows(request.user)
    return render(request, 'plans/social_home.html', {
        'form': form, 'posts': posts, 'moments': moments,
        'destinations': CATALOG_MEDIA[:12],
    })


@login_required(login_url='login')
def social_profile(request, username=None):
    from django.contrib.auth import get_user_model
    User=get_user_model(); target=request.user if not username else get_object_or_404(User,username=username)
    profile=_profile(target); own=target.pk==request.user.pk
    follows=FollowRequest.objects.filter(follower=request.user,followed=target).first()
    if not own and profile.visibility == 'private' and not (follows and follows.status=='accepted'):
        return render(request,'plans/social_profile.html',{'target':target,'profile':profile,'restricted':True,'own':False,'follows':follows})
    form=ProfileForm(request.POST or None,request.FILES or None,instance=profile) if own else None
    if request.method=='POST' and own and form.is_valid(): form.save(); return redirect('social_profile')
    close=CloseFriend.objects.filter(owner=request.user).select_related('friend') if own else []
    close_ids=set(CloseFriend.objects.filter(owner=request.user).values_list('friend_id',flat=True)) if own else set()
    return render(request,'plans/social_profile.html',{'target':target,'profile':profile,'own':own,'form':form,'follows':follows,'close_friends':close,'close_friend_ids':close_ids,'restricted':False})

@login_required(login_url='login')
@require_POST
def follow_toggle(request, username):
    from django.contrib.auth import get_user_model
    target=get_object_or_404(get_user_model(),username=username)
    if target.pk==request.user.pk: return redirect('social_profile')
    edge,created=FollowRequest.objects.get_or_create(follower=request.user,followed=target)
    if not created: edge.delete()
    return redirect('social_profile_user',username=username)

@login_required(login_url='login')
@require_POST
def follow_accept(request, edge_id):
    edge=get_object_or_404(FollowRequest,id=edge_id,followed=request.user); edge.status='accepted'; edge.save(update_fields=['status']); return redirect('social_profile')

@login_required(login_url='login')
@require_POST
def close_friend_toggle(request, user_id):
    from django.contrib.auth import get_user_model
    friend=get_object_or_404(get_user_model(),id=user_id)
    if friend.pk==request.user.pk: return redirect('social_profile')
    edge=CloseFriend.objects.filter(owner=request.user,friend=friend).first()
    if edge:
        edge.delete()
    elif FollowRequest.objects.filter(follower=request.user,followed=friend,status='accepted').exists():
        CloseFriend.objects.create(owner=request.user,friend=friend)
    return redirect('social_profile')

@login_required(login_url='login')
@require_POST
def social_delete_post(request, post_id):
    post=get_object_or_404(TravelPost,id=post_id,author=request.user)
    files=[(f.storage,f.name) for f in [post.photo,post.video] if f]
    with transaction.atomic():
        post.delete()
        for storage,name in files: transaction.on_commit(lambda storage=storage,name=name:storage.delete(name))
    return redirect('social_home')

@login_required(login_url='login')
@require_POST
def social_comment(request, post_id):
    post=get_object_or_404(TravelPost,id=post_id)
    if not _can_view(post.author,post.visibility,post.is_approved,request.user): raise Http404
    form=CommentForm(request.POST)
    if form.is_valid():
        c=form.save(commit=False); c.post=post; c.author=request.user; c.save()
    return redirect('social_home')

@login_required(login_url='login')
def social_moment_create(request):
    form=MomentForm(request.POST or None,request.FILES or None)
    if request.method=='POST' and form.is_valid():
        m=form.save(commit=False); m.author=request.user; m.is_approved=False; m.expires_at=timezone.now()+timedelta(hours=24); m.save()
        if form.moderation_notice:
            from django.contrib import messages
            messages.warning(request, 'Saved as a private 24-hour draft for you only. It was not shared because the local AI check is unavailable.')
        return redirect('social_home')
    return render(request,'plans/moment_form.html',{'form':form})

@login_required(login_url='login')
def social_reels(request):
    reels = _visible_rows(TravelPost, request.user).filter(video__gt='')[:100]
    clip = next((x for x in CATALOG_MEDIA if x['video_url'] and x['video_silent_verified']=='yes'), None)
    return render(request, 'plans/reels.html', {'reels': reels, 'clip': clip})


@login_required(login_url='login')
@require_POST
def react(request, post_id):
    post = get_object_or_404(_visible_rows(TravelPost, request.user), pk=post_id)
    if request.POST.get('like') == '1':
        post.likes.add(request.user)
    else:
        post.likes.remove(request.user)
    return redirect('social_reels' if request.POST.get('source') == 'reels' else 'social_home')


def social_avatar(request, user_id):
    from django.contrib.auth import get_user_model
    target=get_object_or_404(get_user_model(),pk=user_id)
    profile=TravelerProfile.objects.filter(user=target).first()
    if not profile or not profile.avatar: raise Http404
    allowed=(request.user.is_authenticated and (request.user.pk==target.pk or request.user.is_staff))
    if profile.visibility=='public': allowed=True
    elif profile.visibility=='followers' and request.user.is_authenticated:
        allowed=allowed or FollowRequest.objects.filter(follower=request.user,followed=target,status='accepted').exists()
    if not allowed: raise Http404
    try: response=FileResponse(profile.avatar.open('rb'))
    except FileNotFoundError: raise Http404
    response['Cache-Control']='private, no-store';response['X-Content-Type-Options']='nosniff';return response

def social_media(request, kind, media_id):
    model={'post':TravelPost,'moment':TravelMoment}.get(kind)
    if model is None: raise Http404
    obj=get_object_or_404(model,pk=media_id)
    if kind=='moment' and obj.expires_at<=timezone.now(): raise Http404
    if not _can_view(obj.author,obj.visibility,obj.is_approved,request.user): raise Http404
    f=obj.photo or obj.video
    if not f: raise Http404
    try: response=FileResponse(f.open('rb'),content_type=('video/webm' if f.name.lower().endswith('.webm') else 'video/mp4') if obj.video else None)
    except FileNotFoundError: raise Http404
    response['Cache-Control']='private, no-store'; response['X-Content-Type-Options']='nosniff'; return response

@login_required(login_url='login')
@require_POST
def account_delete(request):
    if not request.user.check_password(request.POST.get('password','')):
        return render(request,'plans/delete_account.html',{'error':'Password did not match. Your account was kept.'},status=400)
    user=request.user; files=[]
    profile=TravelerProfile.objects.filter(user=user).first()
    if profile and profile.avatar: files.append((profile.avatar.storage,profile.avatar.name))
    for model in (TravelPost,TravelMoment):
        for obj in model.objects.filter(author=user):
            for f in (obj.photo,obj.video):
                if f: files.append((f.storage,f.name))
    for story in user.travelstory_set.all():
        for photo in story.photos.all():
            if photo.image: files.append((photo.image.storage,photo.image.name))
    logout(request)
    with transaction.atomic():
        user.delete()
        for storage,name in files: transaction.on_commit(lambda storage=storage,name=name:storage.delete(name))
    return redirect('home')



@login_required(login_url='login')
def account_delete_page(request):
    return render(request, 'plans/delete_account.html')


import hashlib
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from .models import CloseFriend, FollowRequest, SavedPlace, TravelMoment, TravelPost, TravelStory

@login_required(login_url='login')
def my_stories_manage(request):
    stories=TravelStory.objects.filter(user=request.user).select_related('place').prefetch_related('photos').order_by('-created_at')
    return render(request,'plans/my_stories.html',{'stories':stories})

@login_required(login_url='login')
def clear_my_history(request):
    saved=SavedPlace.objects.filter(user=request.user)
    stories=TravelStory.objects.filter(user=request.user).prefetch_related('photos')
    story_count=stories.count();saved_count=saved.count()
    photo_count=sum(story.photos.count() for story in stories)
    error=''
    if request.method=='POST':
        if request.POST.get('confirm_clear')!='yes':
            error='Check the confirmation box to clear only your saved places and experiences.'
        else:
            files=[(photo.image.storage,photo.image.name) for story in stories for photo in story.photos.all() if photo.image]
            with transaction.atomic():
                stories.delete();saved.delete()
                for storage,name in files:
                    # A duplicated storage key must not remove a file still
                    # referenced by somebody else's story photo row.
                    if not StoryPhoto.objects.filter(image=name).exists():
                        transaction.on_commit(lambda storage=storage,name=name:storage.delete(name))
            messages.success(request,f'Cleared {saved_count} saved place(s), {story_count} experience(s), and their {photo_count} uploaded story photo(s).')
            return redirect('clear_my_history')
    return render(request,'plans/clear_history.html',{'saved_count':saved_count,'story_count':story_count,'photo_count':photo_count,'error':error})

def demo_social(request):
    return redirect('social_home')

def _visible_rows(model, user):
    from django.db.models import Exists, OuterRef
    following = FollowRequest.objects.filter(follower=user, status='accepted').values('followed_id')
    close = CloseFriend.objects.filter(friend=user).values('owner_id')
    rows = model.objects.filter(
        Q(author=user) |
        Q(visibility='public', is_approved=True, author__traveler_profile__visibility='public') |
        Q(visibility='followers', author_id__in=following) |
        Q(visibility='close_friends', author_id__in=close)
    ).select_related('author', 'place').order_by('-created_at')
    if model == TravelMoment:
        return rows.filter(expires_at__gt=timezone.now())
    return rows.annotate(
        liked=Exists(TravelPost.objects.filter(pk=OuterRef('pk'), likes=user)),
        like_count=Count('likes')
    ).prefetch_related('comments__author')


def _visible_social_rows(user):
    return _visible_rows(TravelPost, user)[:100], _visible_rows(TravelMoment, user)[:100]


@login_required(login_url='login')
@require_GET
def social_refresh(request):
    posts,moments=_visible_social_rows(request.user)
    stamps=[f'p:{p.pk}:{p.created_at.isoformat()}:{p.is_approved}:{p.visibility}:{p.comments.count()}:{p.like_count}' for p in posts]
    stamps += [f'm:{m.pk}:{m.created_at.isoformat()}:{m.expires_at.isoformat()}:{m.is_approved}:{m.visibility}' for m in moments]
    revision=hashlib.sha256('|'.join(stamps).encode()).hexdigest()
    response=JsonResponse({'revision':revision,'visible_posts':len(posts),'active_moments':len(moments),'checked_at':timezone.now().isoformat()})
    response['Cache-Control']='private, no-store';return response

# planb_demo_history_v1



from django.http import FileResponse, Http404
from django.conf import settings as django_settings
from django.views.decorators.cache import never_cache

@never_cache
def service_worker(request):
    """Serve the same-origin root worker so it can control app routes."""
    worker = django_settings.BASE_DIR / 'plans' / 'static' / 'plans' / 'pwa' / 'service-worker.js'
    if not worker.is_file():
        raise Http404
    response = FileResponse(worker.open('rb'), content_type='application/javascript; charset=utf-8')
    response['Service-Worker-Allowed'] = '/'
    response['Cache-Control'] = 'no-cache'
    response['X-Content-Type-Options'] = 'nosniff'
    return response

@never_cache
def install_guide(request):
    return render(request, 'plans/install.html')
