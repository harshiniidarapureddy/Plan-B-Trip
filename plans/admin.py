from django.contrib import admin
from .models import Place, SavedPlace, TravelStory, StoryPhoto


def _check_admin_submission(text, uploads):
    from .moderation import moderate_submission
    moderate_submission(text, uploads)


def _admin_error(request, text):
    if getattr(request, '_messages', None) is not None:
        from django.contrib import messages
        messages.error(request, text)


admin.site.site_header = "Plan B Trip Administration"
admin.site.site_title = "Plan B Trip"
admin.site.index_title = "Travel Management Dashboard"


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'city', 'state',
        'category', 'budget', 'is_hidden_gem'
    )
    search_fields = ('name', 'city', 'state')
    list_filter = ('category', 'state', 'is_hidden_gem')


@admin.register(SavedPlace)
class SavedPlaceAdmin(admin.ModelAdmin):
    list_display = ('user', 'place', 'saved_at')
    search_fields = ('user__username', 'place__name')


@admin.register(TravelStory)
class TravelStoryAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'user', 'place',
        'rating', 'is_approved', 'created_at'
    )

    list_filter = ('is_approved', 'rating', 'best_for')

    search_fields = (
        'title', 'user__username', 'place__name'
    )


    actions = ['approve_stories', 'hide_stories']

    @admin.action(description="Approve selected stories")
    def approve_stories(self, request, queryset):
        from .moderation import ModerationRejected, ModerationUnavailable
        approved = 0
        for story in queryset.prefetch_related('photos'):
            try:
                uploads = [photo.image for photo in story.photos.all()]
                _check_admin_submission(' '.join([story.title, story.experience, story.hidden_spot, story.travel_tip]), uploads)
            except (ModerationRejected, ModerationUnavailable) as exc:
                _admin_error(request, f'{story.title}: {exc}')
                continue
            story.is_approved = True
            story.save(update_fields=['is_approved'])
            approved += 1
        if approved:
            if getattr(request, '_messages', None) is not None:
                from django.contrib import messages
                messages.success(request, f'{approved} story/stories passed the local AI check and were approved.')

    @admin.action(description="Hide selected stories")
    def hide_stories(self, request, queryset):
        queryset.update(is_approved=False)

    def save_model(self, request, obj, form, change):
        if obj.is_approved:
            from .moderation import ModerationRejected, ModerationUnavailable
            was_approved = TravelStory.objects.filter(pk=obj.pk, is_approved=True).exists() if change else False
            if not was_approved:
                try:
                    uploads = [photo.image for photo in obj.photos.all()] if obj.pk else []
                    _check_admin_submission(' '.join([obj.title, obj.experience, obj.hidden_spot, obj.travel_tip]), uploads)
                except (ModerationRejected, ModerationUnavailable) as exc:
                    obj.is_approved = False
                    _admin_error(request, f'Not approved: {exc}')
        super().save_model(request, obj, form, change)

        from .models import StoryPhoto
from django.utils.html import format_html
from django.urls import reverse


@admin.register(StoryPhoto)
class StoryPhotoAdmin(admin.ModelAdmin):

    list_display = (
        'photo_preview',
        'story',
        'is_public',
        'is_approved',
        'uploaded_at',
    )

    list_filter = (
        'is_public',
        'is_approved',
    )

    search_fields = (
        'story__user__username',
        'story__place__name',
    )


    readonly_fields = (
        'photo_preview',
        'is_public',
        'story',
        'uploaded_at',
    )

    exclude = ('image',)

    @admin.display(description="Photo Preview")
    def photo_preview(self, obj):
        if obj and obj.image:
            return format_html(
                '<img src="{}" width="120" '
                'style="border-radius:10px;">',
                reverse('view_photo', args=[obj.pk])
            )
        return "No Photo"

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        if obj.is_approved:
            from .moderation import ModerationRejected, ModerationUnavailable
            previous = StoryPhoto.objects.filter(pk=obj.pk, is_approved=True).exists() if change else False
            if not previous:
                try:
                    story = obj.story
                    _check_admin_submission(' '.join([story.title, story.experience, story.hidden_spot, story.travel_tip]), [obj.image])
                except (ModerationRejected, ModerationUnavailable) as exc:
                    obj.is_approved = False
                    _admin_error(request, f'Not approved: {exc}')
        super().save_model(request, obj, form, change)
from .models import TravelerProfile, FollowRequest, CloseFriend, TravelPost, TravelComment, TravelMoment, TravelReel
admin.site.register(TravelerProfile)
admin.site.register(FollowRequest)
admin.site.register(CloseFriend)
@admin.register(TravelPost)
class TravelPostAdmin(admin.ModelAdmin):
    list_display=('place','author','visibility','is_approved','created_at')
    list_filter=('visibility','is_approved')
    search_fields=('place__name','author__username','caption')
    def save_model(self, request, obj, form, change):
        if obj.is_approved:
            from .moderation import ModerationRejected, ModerationUnavailable
            previous=TravelPost.objects.filter(pk=obj.pk,is_approved=True).exists() if change else False
            if not previous:
                try:
                    _check_admin_submission(obj.caption, [f for f in (obj.photo,obj.video) if f])
                except (ModerationRejected,ModerationUnavailable) as exc:
                    obj.is_approved=False; _admin_error(request,f'Not approved: {exc}')
        super().save_model(request,obj,form,change)
admin.site.register(TravelComment)
@admin.register(TravelMoment)
class TravelMomentAdmin(admin.ModelAdmin):
    list_display=('place','author','visibility','is_approved','expires_at')
    list_filter=('visibility','is_approved')
    def save_model(self, request, obj, form, change):
        if obj.is_approved:
            from .moderation import ModerationRejected, ModerationUnavailable
            previous=TravelMoment.objects.filter(pk=obj.pk,is_approved=True).exists() if change else False
            if not previous:
                try:
                    _check_admin_submission(obj.caption,[f for f in (obj.photo,obj.video) if f])
                except (ModerationRejected,ModerationUnavailable) as exc:
                    obj.is_approved=False;_admin_error(request,f'Not approved: {exc}')
        super().save_model(request,obj,form,change)
admin.site.register(TravelReel)
